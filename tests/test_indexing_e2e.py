import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg import sql

from trage.api import database_url

SECRET = "super-private-fixture@example.test"


def cli(*args, env=None, embedding=None):
    prefix = [sys.executable, "-m", "trage.indexing"]
    if embedding is not None:
        prefix = [
            sys.executable,
            "-c",
            f"from trage import indexing; indexing.google_embedder = lambda _: {embedding}; raise SystemExit(indexing.main())",
        ]
    return subprocess.run(
        [*prefix, *map(str, args)], text=True, capture_output=True, env=env, check=False
    )


def fixture_file(tmp_path, *, broken=False):
    run = {
        "id": "raw-id-" + SECRET,
        "task_id": "31",
        "start_time": "2025-01-01T09:00:00+07:00",
        "end_time": "2025-01-01T09:00:02+07:00",
        "reward_info": {"reward": 0, "answer": SECRET},
        "messages": [
            {
                "role": "assistant",
                "content": SECRET,
                "raw_data": SECRET,
                "tool_calls": [
                    {
                        "id": "call-1",
                        "name": "search_direct_flight",
                        "arguments": {"email": SECRET},
                    },
                    {"id": "call-2", "name": SECRET},
                ],
            },
            {"role": "tool", "id": "call-1", "error": True, "content": SECRET},
        ],
    }
    path = tmp_path / "raw.json"
    path.write_text(
        json.dumps(
            {
                "tasks": [{"evaluation_criteria": SECRET}],
                "simulations": [run] + ([{"id": SECRET}] if broken else []),
            }
        )
    )
    return path


def test_adapter_allowlist_relationships_and_namespace(tmp_path):
    source = fixture_file(tmp_path)
    outputs = [
        cli("adapt", source, "--source", name) for name in ("gpt-4.1", "o4-mini")
    ]
    assert all(r.returncode == 0 and SECRET not in r.stdout + r.stderr for r in outputs)
    first, other = [
        [json.loads(line) for line in r.stdout.splitlines()] for r in outputs
    ]
    assert first[0]["trace_id"] != other[0]["trace_id"]
    assert first[0]["task_id"] == other[0]["task_id"]
    assert first[0]["started_at"] == "2025-01-01T02:00:00Z"
    assert first[0]["outcome"] == "failed"
    assert [s["span_id"] for s in first[1:]] == ["0:0", "0:1", "0:2", "1:0"]
    assert first[3]["tool"] == "other"
    assert first[4]["status"] == "error" and first[4]["tool"] == "search_direct_flight"


def test_signal_extraction_retries_require_matching_arguments(tmp_path):
    source = fixture_file(tmp_path)
    raw = json.loads(source.read_text())

    def call(identifier, args):
        return {
            "role": "assistant",
            "tool_calls": [
                {"id": identifier, "name": "search_direct_flight", "arguments": args}
            ],
        }

    raw["simulations"][0]["messages"] = [
        call("a", {"private": SECRET}),
        {"role": "tool", "id": "a", "error": False, "content": "[]"},
        call("b", {"private": SECRET}),
        {"role": "tool", "id": "b", "error": True, "content": '{"code":"TIMEOUT"}'},
        call("c", {"private": "new query"}),
        {
            "role": "tool",
            "id": "c",
            "error": True,
            "content": "maybe timeout " + SECRET,
        },
        {"role": "tool", "id": "unmatched", "content": "null"},
    ]
    source.write_text(json.dumps(raw))
    result = cli("adapt", source, "--source", "gpt-4.1")
    records = [json.loads(line) for line in result.stdout.splitlines()]
    calls = [r for r in records if r.get("kind") == "tool_call"]
    results = [r for r in records if r.get("kind") == "tool_result"]
    assert result.returncode == 0 and SECRET not in result.stdout + result.stderr
    assert [r["retry_count"] for r in calls] == [0, 1, 0]
    assert [r["result_signal"] for r in results] == [
        "empty_result",
        "timeout",
        "unknown",
        "unknown",
    ]
    assert [r["error_code"] for r in results] == [None, "TIMEOUT", None, None]
    assert calls[1]["retry_after"] == "empty_result"
    assert results[-1]["retry_count"] is None


def test_invalid_simulation_is_safe_and_limit_is_enforced(tmp_path):
    path = fixture_file(tmp_path, broken=True)
    result = cli("adapt", path, "--source", "gpt-4.1")
    assert result.returncode == 1 and "Rejected simulation #2" in result.stderr
    assert SECRET not in result.stdout + result.stderr
    assert cli("adapt", path, "--source", "gpt-4.1", "--limit", 1).returncode == 0
    assert cli("adapt", path, "--source", "gpt-4.1", "--limit", 0).returncode != 0


@pytest.fixture
def db_env():
    if os.getenv("TRAGE_TEST_DB") != "1":
        pytest.skip("requires local pgvector")
    schema = "e2e_" + uuid4().hex
    url = database_url()
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            env = {
                **os.environ,
                "DATABASE_URL": url,
                "PGOPTIONS": f"-c search_path={schema},public",
                "GOOGLE_EMBEDDING_MODEL": "fixture-model",
            }
            assert cli("migrate", env=env).returncode == 0
            assert cli("migrate", env=env).returncode == 0
            with psycopg.connect(
                url, options=env["PGOPTIONS"], autocommit=True
            ) as scoped:
                yield env, scoped
        finally:
            conn.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )


def test_cli_index_retry_late_span_and_rollback(tmp_path, db_env):
    env, conn = db_env
    result = cli("adapt", fixture_file(tmp_path), "--source", "gpt-4.1")
    path = tmp_path / "safe.jsonl"
    path.write_text(result.stdout)
    fake = "lambda texts: [[1.0,0.0] for _ in texts]"
    forbid = "lambda _: (_ for _ in ()).throw(RuntimeError('unexpected call'))"
    first = cli("ingest", path, env=env, embedding=fake)
    assert first.returncode == 0 and "new embeddings: 0" not in first.stdout
    replay = cli("ingest", path, env=env, embedding=forbid)
    assert replay.returncode == 0 and "new embeddings: 0" in replay.stdout
    assert conn.execute("SELECT count(*) FROM spans").fetchone() == (4,)
    assert conn.execute("SELECT count(*) FROM chunks").fetchone() == (4,)
    assert (
        conn.execute("""SELECT count(*) FROM chunks c CROSS JOIN LATERAL unnest(c.span_ids) id
        LEFT JOIN spans s ON s.trace_id=c.trace_id AND s.span_id=id WHERE s.span_id IS NULL""").fetchone()
        == (0,)
    )
    assert conn.execute(
        "SELECT min(embedding <=> '[1,0]'::vector) FROM chunks"
    ).fetchone() == (0.0,)
    assert SECRET not in str(conn.execute("SELECT * FROM chunks").fetchall())
    header, *spans = [json.loads(line) for line in result.stdout.splitlines()]
    late = {**spans[-1], "span_id": "2:0", "sequence": 2, "status": "ok"}
    path.write_text(json.dumps(header) + "\n" + json.dumps(late))
    failed = cli("ingest", path, env=env, embedding="lambda _: []")
    assert failed.returncode == 1 and conn.execute(
        "SELECT count(*) FROM spans"
    ).fetchone() == (4,)
    updated = cli("ingest", path, env=env, embedding=fake)
    assert updated.returncode == 0 and conn.execute(
        "SELECT count(*) FROM spans"
    ).fetchone() == (5,)
    assert conn.execute("SELECT count(*) FROM chunks").fetchone() == (5,)
    assert cli("ingest", path, env=env, embedding=forbid).returncode == 0
    path.write_text(json.dumps(header) + "\n" + json.dumps({**late, "kind": "other"}))
    assert cli("ingest", path, env=env, embedding=fake).returncode == 0
    assert conn.execute(
        "SELECT count(*) FROM chunks WHERE chunk_id='span:2:0'"
    ).fetchone() == (0,)


def test_cli_reuses_identical_text_across_runs(tmp_path, db_env):
    env, conn = db_env
    first = cli("adapt", fixture_file(tmp_path), "--source", "gpt-4.1")
    second = cli("adapt", fixture_file(tmp_path), "--source", "o4-mini")
    path = tmp_path / "one.jsonl"
    path.write_text(first.stdout)
    initial = cli(
        "ingest", path, env=env, embedding="lambda texts: [[1.,0.] for _ in texts]"
    )
    path.write_text(second.stdout)
    replay = cli(
        "ingest",
        path,
        env=env,
        embedding="lambda _: (_ for _ in ()).throw(RuntimeError('must not embed'))",
    )
    assert initial.returncode == replay.returncode == 0
    assert "new embeddings: 0" in replay.stdout
    assert conn.execute(
        "SELECT count(DISTINCT trace_id),count(*) FROM chunks"
    ).fetchone() == (2, 8)


@pytest.mark.parametrize(
    "case",
    [
        "unfinished",
        "cross_trace",
        "unknown_field",
        "bad_version",
        "boolean_version",
        "unsafe_tool",
        "conflicting_span",
        "broken_json",
    ],
)
def test_cli_edge_cases_are_fail_closed(tmp_path, db_env, case):
    env, conn = db_env
    result = cli("adapt", fixture_file(tmp_path), "--source", "gpt-4.1")
    header, span, *_ = [json.loads(line) for line in result.stdout.splitlines()]
    extra = []
    if case == "unfinished":
        header["finished_at"] = None
    elif case == "cross_trace":
        span["trace_id"] = "a" * 64
    elif case == "unknown_field":
        span["raw_data"] = SECRET
    elif case == "bad_version":
        span["schema_version"] = 2
    elif case == "boolean_version":
        span["schema_version"] = True
    elif case == "unsafe_tool":
        span["tool"] = SECRET
    elif case == "conflicting_span":
        extra.append(json.dumps({**span, "kind": "user"}))
    elif case == "broken_json":
        extra.append('{"private":"' + SECRET)
    path = tmp_path / "edge.jsonl"
    path.write_text("\n".join([json.dumps(header), json.dumps(span), *extra]))
    outcome = cli(
        "ingest",
        path,
        env=env,
        embedding="lambda _: (_ for _ in ()).throw(RuntimeError('must not embed'))",
    )
    assert outcome.returncode == (0 if case == "unfinished" else 1)
    assert SECRET not in outcome.stdout + outcome.stderr
    assert conn.execute("SELECT count(*) FROM chunks").fetchone() == (0,)
    assert conn.execute("SELECT count(*) FROM runs").fetchone() == (
        int(case == "unfinished"),
    )


@pytest.fixture
def query_http(tmp_path, db_env, request):
    env, conn = db_env
    records = []
    for prefix, source, outcome, tool in [
        ("a", "gpt-4.1", "failed", "search_direct_flight"),
        ("b", "o4-mini", "passed", "get_flight_status"),
    ]:
        trace = prefix * 64
        records.extend(
            [
                {
                    "schema_version": 1,
                    "type": "run",
                    "trace_id": trace,
                    "task_id": "d" * 64,
                    "source": source,
                    "outcome": outcome,
                    "finished_at": "2025-01-01T00:00:00Z",
                },
                {
                    "schema_version": 1,
                    "type": "span",
                    "trace_id": trace,
                    "span_id": "0:0",
                    "sequence": 0,
                    "kind": "tool_result",
                    "tool": tool,
                    "status": "ok",
                },
            ]
        )
        if getattr(request, "param", 0) == 4:
            records.extend(
                {
                    "schema_version": 1,
                    "type": "span",
                    "trace_id": trace,
                    "span_id": f"{i}:0",
                    "sequence": i,
                    "kind": "assistant",
                    "status": "observed",
                }
                for i in range(1, 24)
            )
            if prefix == "a":
                records.extend(
                    [
                        {
                            "schema_version": 1,
                            "type": "span",
                            "trace_id": trace,
                            "span_id": "24:0",
                            "sequence": 24,
                            "kind": "tool_result",
                            "tool": tool,
                            "status": "error",
                            "error_code": "INSUFFICIENT_SEATS",
                        },
                        {
                            "schema_version": 1,
                            "type": "span",
                            "trace_id": trace,
                            "span_id": "25:0",
                            "sequence": 25,
                            "kind": "tool_call",
                            "tool": tool,
                            "status": "observed",
                            "retry_count": 1,
                            "retry_after": "empty_result",
                        },
                    ]
                )
        if getattr(request, "param", 0) == 5 and prefix == "a":
            records.append(
                {
                    "schema_version": 1,
                    "type": "span",
                    "trace_id": trace,
                    "span_id": "1:0",
                    "sequence": 1,
                    "kind": "tool_result",
                    "tool": "calculate",
                    "status": "ok",
                    "result_signal": "unknown",
                }
            )
    path = tmp_path / "seed.jsonl"
    path.write_text("\n".join(map(json.dumps, records)))
    assert (
        cli(
            "ingest", path, env=env, embedding="lambda texts: [[1.,0.] for _ in texts]"
        ).returncode
        == 0
    )
    port = socket.socket()
    port.bind(("127.0.0.1", 0))
    number = port.getsockname()[1]
    port.close()
    server = subprocess.Popen(
        [
            sys.executable,
            "-c",
            """
from importlib import import_module
import os
from trage.query import Claim, Explanation
import uvicorn
q = import_module('trage.query')
q.embed_question = lambda question, model: [1.,0.] if question in {'search_direct_flight','get_flight_status'} else (_ for _ in ()).throw(ValueError())
def explain(evidence):
    mode = os.environ.get('TRAGE_TEST_BAD_CITATION')
    if mode == '2':
        raise RuntimeError('synthetic outage')
    return Explanation(claims=[Claim(text='fixture', evidence_ids=['E999' if mode == '1' else 'E1'])])
q.explain = explain
uvicorn.run('trage.api:app',host='127.0.0.1',port=int(__import__('sys').argv[1]),log_level='warning')
""",
            str(number),
        ],
        env={
            **env,
            "TRAGE_QUERY_TOKEN": "fixture-token",
            "OPENROUTER_QUERY_MODEL": ""
            if getattr(request, "param", 0) == 3
            else "fixture-chat",
            "TRAGE_TEST_BAD_CITATION": str(getattr(request, "param", 0)),
        },
    )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{number}",
            headers={"Authorization": "Bearer fixture-token"},
        ) as client:
            for _ in range(100):
                try:
                    if client.get("/healthz").is_success:
                        break
                except httpx.HTTPError:
                    if server.poll() is not None:
                        raise RuntimeError("test server exited") from None
                    time.sleep(0.03)
            else:
                raise RuntimeError("test server did not start")
            yield client, conn
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_live_http_benchmark(query_http):
    from trage.evaluate import evaluate

    client, _ = query_http
    path = Path(__file__).resolve().parents[1] / "benchmark" / "mvp-smoke.jsonl"
    cases = [json.loads(line) for line in path.read_text().splitlines()]
    report = evaluate(client, cases, concurrency=5)
    assert all(
        row["timings_ms"]["generation_ms"] == 0
        for group in report
        for row in group["cases"]
    )
    assert all(
        group["correctness"] == 1 and group["http_error_rate"] == 0 for group in report
    )
    assert all(
        group["recall_at_5"] == 1
        for group in report
        if group["recall_at_5"] is not None
    )
    print(json.dumps(report))


def test_live_http_session_expiry(query_http):
    client, conn = query_http
    session = str(uuid4())
    client.post(
        "/query",
        json={"question": "Open run", "session_id": session, "trace_id": "a" * 64},
    ).raise_for_status()
    followup = client.post(
        "/query", json={"question": "Open that run", "session_id": session}
    ).json()
    conn.execute("UPDATE query_sessions SET expires_at=now()-interval '1 second'")
    expired = client.post(
        "/query", json={"question": "Open that run", "session_id": session}
    ).json()
    assert followup["run"]["trace_id"] == "a" * 64
    assert expired["reason"] == "missing_trace_reference"


@pytest.mark.parametrize("query_http", [1], indirect=True)
def test_live_http_invalid_citation_abstains(query_http):
    client, _ = query_http
    result = client.post(
        "/query",
        json={"question": "search_direct_flight", "outcome": "failed", "explain": True},
    ).json()
    assert result["reason"] == "invalid_or_missing_citations"
    assert "claims" not in result


@pytest.mark.parametrize("query_http", [2], indirect=True)
def test_live_http_chat_failure_preserves_evidence(query_http):
    client, _ = query_http
    response = client.post(
        "/query",
        json={"question": "search_direct_flight", "outcome": "failed", "explain": True},
    )
    result = response.json()
    assert response.status_code == 200
    assert (
        result["status"] == "degraded" and result["reason"] == "generation_unavailable"
    )
    assert result["evidence"] and result["claims"] == []


@pytest.mark.parametrize("query_http", [3], indirect=True)
def test_live_http_explain_without_model_reports_degraded(query_http):
    client, _ = query_http
    response = client.post(
        "/query",
        json={"question": "search_direct_flight", "outcome": "failed", "explain": True},
    )
    result = response.json()
    assert response.status_code == 200
    assert (
        result["status"] == "degraded"
        and result["reason"] == "generation_not_configured"
    )
    assert result["evidence"] and result["claims"] == []
    assert result["timings_ms"]["generation_ms"] == 0


def test_live_http_keyword_maps_natural_language_to_tool_evidence(query_http):
    client, _ = query_http
    response = client.post(
        "/query",
        json={
            "question": "Find a run that looked for a nonstop flight",
            "outcome": "failed",
        },
    )
    result = response.json()
    assert response.status_code == 200 and result["status"] == "ok"
    assert (
        result["timings_ms"]["embedding_ms"]
        == result["timings_ms"]["generation_ms"]
        == 0
    )
    assert {item["trace_id"] for item in result["evidence"]} == {"a" * 64}
    assert result["evidence"][0]["spans"][0]["tool"] == "search_direct_flight"


@pytest.mark.parametrize("query_http", [4], indirect=True)
def test_live_http_pages_long_runs_and_filters_real_tool_errors(query_http):
    client, _ = query_http
    trace = "a" * 64
    first = client.post(
        "/query", json={"question": "Open run", "trace_id": trace}
    ).json()
    next_offset = first["evidence_pages"][0]["next_offset"]
    lookup = client.post(
        "/query",
        json={"question": "Open run", "trace_id": trace, "span_offset": next_offset},
    ).json()
    compare = client.post(
        "/query",
        json={
            "question": "Compare versions",
            "trace_id": trace,
            "span_offset": next_offset,
        },
    ).json()
    errors = client.post(
        "/query", json={"question": "Find runs with tool errors"}
    ).json()
    retries = client.post(
        "/query",
        json={
            "question": "Which runs repeated a search after getting an empty result?"
        },
    ).json()
    assert len(first["evidence"]) == 20 and next_offset == 20
    assert [s["span_id"] for s in lookup["evidence"]] == [
        f"{i}:0" for i in range(20, 26)
    ]
    assert all(p["next_offset"] is None for p in compare["evidence_pages"])
    assert len(compare["evidence"]) == 10
    assert {row["trace_id"] for row in errors["evidence"]} == {trace}
    assert any(
        s["error_code"] == "INSUFFICIENT_SEATS"
        for row in errors["evidence"]
        for s in row["spans"]
    )
    assert any(
        s["retry_after"] == "empty_result"
        for row in retries["evidence"]
        for s in row["spans"]
    )


def test_live_http_listing_paginates_distinct_spans_without_providers(query_http):
    client, _ = query_http
    query = {
        "question": "List tool results",
        "explain": True,
        "listing": {"status": "ok", "limit": 1},
    }
    first = client.post("/query", json=query).json()
    second = client.post(
        "/query",
        json={
            **query,
            "listing": {**query["listing"], "offset": first["page"]["next_offset"]},
        },
    ).json()
    assert first["page"]["next_offset"] == 1 and second["page"]["next_offset"] is None
    assert [p["evidence"][0]["trace_id"] for p in (first, second)] == [
        "a" * 64,
        "b" * 64,
    ]
    assert all(
        p["timings_ms"]["embedding_ms"] == p["timings_ms"]["generation_ms"] == 0
        for p in (first, second)
    )


def test_live_http_listing_reports_filtered_total_even_on_empty_page(query_http):
    client, _ = query_http
    payload = {
        "question": "Liệt kê kết quả",
        "listing": {"status": "ok", "offset": 5, "limit": 1, "include_total": True},
    }
    response = client.post("/query", json=payload)
    assert response.status_code == 200
    assert response.json()["evidence"] == []
    assert response.json()["page"] == {
        "offset": 5,
        "limit": 1,
        "next_offset": None,
        "total_matches": 2,
    }


def test_live_http_listing_requires_a_filter(query_http):
    client, _ = query_http
    response = client.post("/query", json={"question": "List tools", "listing": {}})
    assert response.status_code == 200
    assert response.json()["reason"] == "listing_filter_required"


def test_live_http_keyword_abstains_when_only_generic_terms_match(query_http):
    client, _ = query_http
    response = client.post(
        "/query",
        json={
            "question": "Show an assistant tool result about a passport",
            "explain": True,
        },
    )
    result = response.json()
    assert response.status_code == 200
    assert (
        result["status"] == "insufficient_evidence"
        and result["reason"] == "unsupported_keyword_intent"
    )
    assert "evidence" not in result and result["timings_ms"]["generation_ms"] == 0


@pytest.mark.parametrize("query_http", [5], indirect=True)
def test_live_http_empty_calculation_does_not_match_ordinary_result(query_http):
    client, _ = query_http
    control = client.post(
        "/query", json={"question": "Agent gọi công cụ tính toán ở lần chạy nào?"}
    )
    empty = client.post(
        "/query", json={"question": "Tìm kết quả trả rỗng khi gọi lệnh tính toán."}
    )
    assert control.status_code == empty.status_code == 200
    assert any(
        s["tool"] == "calculate" for e in control.json()["evidence"] for s in e["spans"]
    )
    assert empty.json()["status"] == "insufficient_evidence"
    assert empty.json()["reason"] == "no_matching_evidence" and not empty.json().get(
        "evidence"
    )


def test_live_http_rejects_revoked_token(query_http):
    client, _ = query_http
    result = client.post(
        "/query",
        headers={"Authorization": "Bearer old-or-revoked"},
        json={"question": "Count runs"},
    )
    assert result.status_code == 401
