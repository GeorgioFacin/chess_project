import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = Path(__file__).resolve().parent.parent / "chess_games.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS games (
                uuid TEXT PRIMARY KEY,
                timestamp TEXT,
                time_class TEXT
            )
            """
        )


def sync_chess_com_games() -> None:
    headers = {
        "User-Agent": "MeinSchachSkript/1.0 (contact: i.drm@gmx.de)"
    }
    try:
        resp = requests.get(
            "https://api.chess.com/pub/player/limotaz/games/2026/12",
            headers=headers,
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        print(f"Warnung: Chess.com Sync fehlgeschlagen: {exc}")
        return

    games = payload.get("games") or []
    with get_conn() as conn:
        for game in games:
            uuid = game.get("uuid")
            timestamp = game.get("end_time")
            time_class = game.get("time_class")
            if uuid is None:
                continue
            conn.execute(
                "INSERT OR IGNORE INTO games (uuid, timestamp, time_class) VALUES (?, ?, ?)",
                (uuid, str(timestamp) if timestamp is not None else None, time_class),
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    sync_chess_com_games()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # bei Bedarf auf konkrete Server-URL einschränken
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/games")
def list_games(time_class: str | None = Query(default=None)):
    with get_conn() as conn:
        if time_class and time_class != "all":
            rows = conn.execute(
                """
                SELECT uuid, timestamp, time_class
                FROM games
                WHERE time_class = ?
                ORDER BY CAST(timestamp AS INTEGER) DESC
                """,
                (time_class,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT uuid, timestamp, time_class
                FROM games
                ORDER BY CAST(timestamp AS INTEGER) DESC
                """
            ).fetchall()

        counts = {
            r["time_class"]: r["cnt"]
            for r in conn.execute(
                "SELECT time_class, COUNT(*) AS cnt FROM games GROUP BY time_class"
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

    return {"total": sum(counts.values()), "counts": counts, "games": items}
