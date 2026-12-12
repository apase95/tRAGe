"""Opt-in provider smoke checks. All requests use synthetic data."""

import math
import os

import httpx
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, SecretStr


class SmokeReply(BaseModel):
    status: str


def google(model: str) -> None:
    vector = GoogleGenerativeAIEmbeddings(
        model=model,
        api_key=SecretStr(os.environ["GOOGLE_API_KEY"]),
        request_options={"timeout": 20},
    ).embed_query("A synthetic tRAGe readiness check.")
    if not vector or not all(math.isfinite(value) for value in vector):
        raise ValueError("invalid embedding")
    print(f"Google [{model}]: PASS ({len(vector)} dimensions)")


def openrouter_decision(model: str) -> None:
    with httpx.Client(timeout=20) as client:
        response = client.post(
            "https://openrouter.ai/api/alpha/decisions",
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json={
                "model": model,
                "state": "The search tool returned zero results. Retrying is possible.",
                "questions": {
                    "empty": {
                        "type": "noul",
                        "instructions": "Were there zero results?",
                    },
                    "outcome": {
                        "type": "choice",
                        "criteria": {
                            "empty": "Zero results",
                            "success": "Found results",
                        },
                    },
                    "severity": {
                        "type": "score",
                        "criteria": [
                            "No failure",
                            "Recoverable failure",
                            "Permanent failure",
                        ],
                    },
                },
            },
        )
        response.raise_for_status()
    answers = response.json()["answers"]
    if not (
        answers["empty"]["type"] == "noul"
        and 0.5 < answers["empty"]["noul"] <= 1
        and answers["outcome"]["type"] == "choice"
        and answers["outcome"]["choice"] == "empty"
        and answers["severity"]["type"] == "score"
        and 0.5 <= answers["severity"]["score"] <= 1.5
    ):
        raise ValueError("unexpected decision response")
    print(f"OpenRouter Decisions [{model}]: PASS (noul, choice, score)")


def openrouter_chat(model: str) -> None:
    llm = ChatOpenAI(
        model=model,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        base_url="https://openrouter.ai/api/v1",
        timeout=20,
        max_retries=0,
    )
    reply = llm.with_structured_output(SmokeReply, method="json_schema").invoke(
        "Synthetic tRAGe smoke check. Set the status field to ok."
    )
    if not isinstance(reply, SmokeReply) or reply.status != "ok":
        raise ValueError("invalid structured response")
    print(f"OpenRouter Chat [{model}]: PASS (structured output)")


def main() -> int:
    load_dotenv()
    checks = [
        (
            "Google",
            "GOOGLE_API_KEY",
            os.getenv("GOOGLE_EMBEDDING_MODEL", "gemini-embedding-001"),
            google,
        ),
        (
            "OpenRouter Decisions",
            "OPENROUTER_API_KEY",
            os.getenv("OPENROUTER_DECISION_MODEL")
            or os.getenv("OPENROUTE_DECISION_MODEL")
            or "perplexity/pplx-decider-flash-v1.3:free",
            openrouter_decision,
        ),
    ]
    if chat_model := os.getenv("OPENROUTER_SMOKE_MODEL"):
        checks.append(
            ("OpenRouter Chat", "OPENROUTER_API_KEY", chat_model, openrouter_chat)
        )
    failed = False
    for label, key_var, model, check in checks:
        if not os.getenv(key_var) or not model:
            print(f"{label}: SKIPPED (missing key or model configuration)")
            failed = True
            continue
        try:
            check(model)
        except Exception as exc:  # noqa: BLE001 — redact all provider failures at the CLI boundary
            # Provider exception messages may contain request details. Never print them.
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else getattr(exc, "status_code", None) or getattr(exc, "code", None)
            )
            suffix = f", status {status}" if isinstance(status, int) else ""
            print(f"{label} [{model}]: FAIL ({type(exc).__name__}{suffix})")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
