"""Peavalu Päevik — sünkroniseerimise backend.

Väike FastAPI + SQLite teenus. Frontend (GitHub Pages) saadab kogu oma
kirjete komplekti POST /sync -i, server merge'ib selle andmebaasi
kirje kaupa (uuem `ts` võidab) ja tagastab terve merge'itud komplekti.

Keskkonnamuutujad:
    FAMILY_API_KEY    kohustuslik; jagatud pere-võti (X-Api-Key päis)
    DB_PATH           SQLite faili tee (vaikimisi /data/headache.db)
    ALLOWED_ORIGINS   komadega eraldatud CORS-originid
                      (vaikimisi https://hn-boop.github.io)
"""

import json
import os
import sqlite3
import time
from contextlib import closing

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB_PATH = os.environ.get("DB_PATH", "/data/headache.db")
API_KEY = os.environ.get("FAMILY_API_KEY", "")
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get("ALLOWED_ORIGINS", "https://hn-boop.github.io").split(",")
    if o.strip()
]

app = FastAPI(title="Peavalu Päevik sync", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Api-Key"],
)


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id   TEXT PRIMARY KEY,
            ts   INTEGER NOT NULL,
            data TEXT NOT NULL
        )
        """
    )
    return conn


def require_key(x_api_key: str | None) -> None:
    if not API_KEY:
        raise HTTPException(500, "Server: FAMILY_API_KEY on seadmata")
    if x_api_key != API_KEY:
        raise HTTPException(401, "Vale API võti")


class SyncBody(BaseModel):
    entries: list[dict] = []


@app.get("/health")
def health() -> dict:
    with closing(get_db()) as conn:
        n = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    return {"ok": True, "entries": n}


@app.post("/sync")
def sync(body: SyncBody, x_api_key: str | None = Header(default=None)) -> dict:
    require_key(x_api_key)
    now_ms = int(time.time() * 1000)

    with closing(get_db()) as conn:
        for entry in body.entries:
            eid = entry.get("id")
            if not eid:
                continue
            ets = int(entry.get("ts") or now_ms)
            row = conn.execute("SELECT ts FROM entries WHERE id = ?", (eid,)).fetchone()
            if row is None or ets >= row[0]:
                conn.execute(
                    """
                    INSERT INTO entries (id, ts, data) VALUES (?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET ts = excluded.ts, data = excluded.data
                    """,
                    (eid, ets, json.dumps(entry, ensure_ascii=False)),
                )
        conn.commit()
        rows = conn.execute("SELECT data FROM entries ORDER BY ts DESC").fetchall()

    merged = [json.loads(r[0]) for r in rows]
    return {"entries": merged, "serverTime": now_ms}
