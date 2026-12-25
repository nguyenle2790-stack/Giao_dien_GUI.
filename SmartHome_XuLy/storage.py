"""Kho cục bộ. Mỗi lần nhập thành công lưu lại nguồn và chuỗi thời gian."""

import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np


def clock():
    return datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M:%S")


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(self.path, timeout=2)
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, val TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY,kind TEXT, name TEXT,loaded TEXT);
        CREATE TABLE IF NOT EXISTS samples(source INTEGER REFERENCES sources(id) ON DELETE CASCADE,
            t TEXT,temp REAL,humidity REAL,gas REAL,wind REAL,code INTEGER,PRIMARY KEY(source,t));
        CREATE TABLE IF NOT EXISTS forecasts(source INTEGER REFERENCES sources(id) ON DELETE CASCADE,
            issued TEXT,target TEXT,temp REAL,humidity REAL,PRIMARY KEY(source,issued));
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,created TEXT,simulation TEXT,
            device TEXT,info TEXT,source INTEGER);
        """)

    def put(self, key, value):
        self.db.execute(
            "INSERT OR REPLACE INTO settings VALUES(?,?)",
            (key, json.dumps(value, ensure_ascii=False)),
        )

    def get(self, key, default=None):
        row = self.db.execute("SELECT val FROM settings WHERE k=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def save(self, kind, name, frame, forecast=None):
        times = frame.index.strftime("%Y-%m-%d %H:%M:%S")
        with self.db:
            sid = self.db.execute(
                "INSERT INTO sources(kind,name,loaded) VALUES(?,?,?)",
                (kind, name, clock()),
            ).lastrowid
            data = frame.reindex(
                columns=["temperature", "humidity", "gas", "wind_speed", "weather_code"]
            )
            self.db.executemany(
                "INSERT INTO samples VALUES(?,?,?,?,?,?,?)",
                (
                    (sid, t, *v)
                    for t, v in zip(times, data.itertuples(index=False, name=None))
                ),
            )
            if forecast is not None:
                targets = (frame.index + pd.Timedelta(hours=1)).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                valid = np.flatnonzero(np.isfinite(forecast).all(axis=1))
                self.db.executemany(
                    "INSERT INTO forecasts VALUES(?,?,?,?,?)",
                    (
                        (
                            sid,
                            times[i],
                            targets[i],
                            float(forecast[i, 0]),
                            float(forecast[i, 1]),
                        )
                        for i in valid
                    ),
                )
            self.put(kind, sid)
            if name == "Open-Meteo":
                self.put("cache", sid)
                self.put("outlook", frame.attrs.get("outlook", []))
            # Giữ mười bản gần nhất của mỗi loại và bản API cuối cùng.
            self.db.execute(
                """DELETE FROM sources WHERE kind=? AND id NOT IN
            (SELECT id FROM sources WHERE kind=? ORDER BY id DESC LIMIT 10)
            AND id!=?""",
                (kind, kind, self.get("cache", -1)),
            )
        return sid

    def restore(self, key):
        sid = self.get(key)
        row = self.db.execute(
            "SELECT kind,name,loaded FROM sources WHERE id=?", (sid,)
        ).fetchone()
        if not row:
            return None
        columns = "temp AS temperature,humidity," + (
            "gas" if row[0] == "room" else "wind AS wind_speed,code AS weather_code"
        )
        frame = pd.read_sql_query(
            "SELECT t AS timestamp,"
            + columns
            + " FROM samples WHERE source=? ORDER BY t",
            self.db,
            params=(sid,),
            parse_dates=["timestamp"],
            index_col="timestamp",
        )
        if row[1] == "Open-Meteo":
            frame.attrs["outlook"] = self.get("outlook", [])
        return frame, row[1], row[2]

    def log(self, simulation, device, info, states=None):
        with self.db:
            self.db.execute(
                "INSERT INTO events(created,simulation,device,info,source) VALUES(?,?,?,?,?)",
                (clock(), str(simulation), device, info, self.get("room")),
            )
            if states is not None:
                self.put("devices", states)

    def rows(self, tab, date=""):
        queries = [
            "SELECT created,simulation,device,info FROM events WHERE simulation LIKE ? ORDER BY id DESC",
            "SELECT issued,target,round(temp,2),round(humidity,2) FROM forecasts WHERE source=(SELECT val FROM settings WHERE k='weather') AND issued LIKE ? ORDER BY issued DESC",
            "SELECT loaded,CASE kind WHEN 'room' THEN 'Trong nhà' ELSE 'Ngoài trời' END,name,(SELECT count(*) FROM samples WHERE source=sources.id) FROM sources WHERE loaded LIKE ? ORDER BY id DESC",
        ]
        return self.db.execute(queries[tab], (date + "%",)).fetchall()
