import os

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from trage.query import router

LOCAL_DATABASE_URL = "postgresql://trage:trage-local@127.0.0.1:55433/trage"

app = FastAPI(title="tRAGe")
app.include_router(router)


def database_url() -> str:
    return os.getenv("DATABASE_URL", LOCAL_DATABASE_URL)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/readyz")
def ready():
    try:
        with psycopg.connect(database_url(), connect_timeout=2) as connection:
            connection.execute("SELECT '[1,0]'::vector <=> '[1,0]'::vector")
    except psycopg.Error:
        return JSONResponse({"status": "not_ready"}, status_code=503)
    return {"status": "ready"}


load_dotenv()
