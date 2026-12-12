import json
import os
import subprocess
import sys
from uuid import uuid4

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
