#uvicorn backend.main:app --reload --port 8000
#.venv/bin/activate


import sqlite3
import requests
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

# deal later with time zone



app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


conn=sqlite3.connect("chess_games.db")


conn.execute("""
CREATE TABLE IF NOT EXISTS games (
    uuid TEXT PRIMARY KEY,
    timestamp TEXT,
    time_class TEXT
)
""")




headers = {
    "User-Agent": "MeinSchachSkript/1.0 (contact: i.drm@gmx.de)"
}
response = requests.get("https://api.chess.com/pub/player/limotaz/games/2026/12", headers=headers)
data = response.json()



loop_index=0


for game in data["games"]:

    
    timestamp = data["games"][loop_index]["end_time"]
    uuid = data["games"][loop_index]["uuid"]
    time_class = data["games"][loop_index]["time_class"]

    conn.execute("""
        INSERT OR IGNORE INTO games VALUES (?,?,?)
    """, (
        uuid, timestamp, time_class
    ))

    conn.commit()

    dt = datetime.fromtimestamp(timestamp)

    print(uuid)
    loop_index +=1




@app.get("/api/games")
def list_games(time_class: str | None = Query(default=None)):
    with conn:
        if time_class and time_class != "all":
            rows = conn.execute(
                "SELECT uuid, timestamp, time_class FROM games WHERE time_class = ? ORDER BY CAST(timestamp AS INTEGER) DESC",
                (time_class,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT uuid, timestamp, time_class FROM games ORDER BY CAST(timestamp AS INTEGER) DESC"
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
            iso = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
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


    
   





