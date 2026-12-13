import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from trage.api import app, database_url
from trage.query import mask_question

client = TestClient(app)


def test_embedding_question_masks_database_credentials(monkeypatch):
    configured = "postgresql://dev:secret-value@127.0.0.1:5432/app"
    monkeypatch.setenv("DATABASE_URL", configured)
    question = f"Debug {configured} and postgres://backup:another-secret@db.local/app"
    masked = mask_question(question)
    assert "secret-value" not in masked and "another-secret" not in masked
    assert "[secret]" in masked and "postgres://[credentials]@db.local/app" in masked


def test_health_does_not_need_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1:1/trage")
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_fails_without_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1:1/trage")
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}


@pytest.mark.skipif(
    os.getenv("TRAGE_TEST_DB") != "1", reason="requires a local pgvector DB"
)
def test_local_pgvector_readiness_and_ranking():
    assert client.get("/readyz").json() == {"status": "ready"}
    with psycopg.connect(database_url(), connect_timeout=2) as connection:
        connection.execute("CREATE TEMP TABLE smoke (label text, embedding vector(2))")
        connection.execute(
            "INSERT INTO smoke VALUES ('far', '[0,1]'), ('near', '[1,0]')"
        )
        rows = connection.execute(
            "SELECT label FROM smoke ORDER BY embedding <=> '[1,0]'::vector"
        ).fetchall()
    assert rows == [("near",), ("far",)]
