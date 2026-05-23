import sqlite3
import os
import time

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "star_monitor.db")


def get_conn(path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS star_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            repo TEXT NOT NULL,
            stars INTEGER NOT NULL,
            timestamp REAL NOT NULL
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_repo_ts ON star_snapshots(repo, timestamp)
    """)
    conn.commit()
    return conn


def record_star(conn: sqlite3.Connection, repo: str, stars: int):
    conn.execute(
        "INSERT INTO star_snapshots (repo, stars, timestamp) VALUES (?, ?, ?)",
        (repo, stars, time.time())
    )
    conn.commit()


def get_latest_star(conn: sqlite3.Connection, repo: str) -> int | None:
    row = conn.execute(
        "SELECT stars FROM star_snapshots WHERE repo = ? ORDER BY timestamp DESC LIMIT 1",
        (repo,)
    ).fetchone()
    return row[0] if row else None


def get_star_at(conn: sqlite3.Connection, repo: str, since_ts: float) -> int | None:
    row = conn.execute(
        "SELECT stars FROM star_snapshots WHERE repo = ? AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1",
        (repo, since_ts)
    ).fetchone()
    return row[0] if row else None


def get_history(conn: sqlite3.Connection, repo: str, limit: int = 100) -> list[tuple[int, float]]:
    rows = conn.execute(
        "SELECT stars, timestamp FROM star_snapshots WHERE repo = ? ORDER BY timestamp ASC LIMIT ?",
        (repo, limit)
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def cleanup_old_records(conn: sqlite3.Connection, days: int = 90):
    cutoff = time.time() - days * 86400
    conn.execute("DELETE FROM star_snapshots WHERE timestamp < ?", (cutoff,))
    conn.commit()
