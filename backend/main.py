import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = Path(__file__).resolve().parent.parent / "chess_games.db"
DEFAULT_USERNAME = "limotaz"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,50}$")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def validate_username(username: str) -> str:
    cleaned = username.strip().lower()
    if not USERNAME_RE.match(cleaned):
        raise HTTPException(status_code=400, detail="Ungültiger Benutzername.")
    return cleaned


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS games (
                username TEXT NOT NULL DEFAULT 'limotaz',
                uuid TEXT NOT NULL,
                timestamp TEXT,
                time_class TEXT,
                PRIMARY KEY (username, uuid)
            )
            """
        )
        # Migration für bestehende DB ohne username-Spalte
        cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(games)").fetchall()
        }
        if "username" not in cols:
            conn.execute(
                "ALTER TABLE games ADD COLUMN username TEXT NOT NULL DEFAULT 'limotaz'"
            )


def sync_chess_com_games(
    username: str = DEFAULT_USERNAME,
    year: int | None = None,
    month: int | None = None,
) -> dict:
    user = validate_username(username)
    now = datetime.now(timezone.utc)
    y = year or now.year
    m = month or now.month

    headers = {
        "User-Agent": "MeinSchachSkript/1.0 (contact: i.drm@gmx.de)"
    }
    url = f"https://api.chess.com/pub/player/{user}/games/{y}/{m:02d}"

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 404:
            return {"username": user, "year": y, "month": m, "fetched": 0, "inserted": 0}
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        print(f"Warnung: Chess.com Sync für '{user}' fehlgeschlagen: {exc}")
        raise HTTPException(status_code=502, detail="Chess.com API nicht erreichbar.")

    games = payload.get("games") or []
    inserted = 0

    with get_conn() as conn:
        for game in games:
            uuid = game.get("uuid")
            if not uuid:
                continue
            timestamp = game.get("end_time")
            time_class = game.get("time_class")
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO games (username, uuid, timestamp, time_class)
                VALUES (?, ?, ?, ?)
                """,
                (
                    user,
                    uuid,
                    str(timestamp) if timestamp is not None else None,
                    time_class,
                ),
            )
            inserted += cur.rowcount

    return {
        "username": user,
        "year": y,
        "month": m,
        "fetched": len(games),
        "inserted": inserted,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        sync_chess_com_games(DEFAULT_USERNAME, 2026, 12)
    except HTTPException:
        pass
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/sync")
def sync_games(
    username: str = Query(default=DEFAULT_USERNAME),
    year: int = Query(default=2026, ge=2007, le=2100),
    month: int = Query(default=12, ge=1, le=12),
):
    return sync_chess_com_games(username=username, year=year, month=month)


@app.get("/api/games")
def list_games(
    username: str = Query(default=DEFAULT_USERNAME),
    time_class: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=2007, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    sync: bool = Query(default=False),
):
    user = validate_username(username)

    if sync:
        sync_chess_com_games(username=user, year=year, month=month)

    where = ["username = ?"]
    params: list = [user]

    if time_class and time_class != "all":
        where.append("time_class = ?")
        params.append(time_class)

    where_sql = " AND ".join(where)

    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT uuid, timestamp, time_class
            FROM games
            WHERE {where_sql}
            ORDER BY CAST(timestamp AS INTEGER) DESC
            """,
            params,
        ).fetchall()

        counts = {
            r["time_class"]: r["cnt"]
            for r in conn.execute(
                """
                SELECT time_class, COUNT(*) AS cnt
                FROM games
                WHERE username = ?
                GROUP BY time_class
                """,
                (user,),
            ).fetchall()
        }

    items = []
    for r in rows:
        ts = r["timestamp"]
        try:
            iso = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M UTC"
            )
        except (ValueError, TypeError):
            iso = str(ts)
        items.append(
            {
                "uuid": r["uuid"],
                "timestamp": ts,
                "date_utc": iso,
                "time_class": r["time_class"],
            }
        )

    return {
        "username": user,
        "total": sum(counts.values()),
        "counts": counts,
        "games": items,
    }
