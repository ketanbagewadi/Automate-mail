import sqlite3
from datetime import datetime, timedelta, timezone

# pending, sending, accepted, failed, unknown


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Tracker:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS emails (
                 email TEXT PRIMARY KEY, status TEXT, attempts INTEGER,
                 updated_at TEXT, message_id TEXT, error TEXT)"""
        )
        # A row left in "sending" means the app stopped mid-send.
        self.db.execute(
            "UPDATE emails SET status='unknown', error='Stopped during send' "
            "WHERE status='sending'"
        )
        self.db.commit()

    def get(self, email):
        return self.db.execute("SELECT * FROM emails WHERE email=?", (email,)).fetchone()

    def save(self, email, status, attempts, message_id="", error=""):
        self.db.execute(
            "INSERT OR REPLACE INTO emails VALUES (?,?,?,?,?,?)",
            (email, status, attempts, now(), message_id, error),
        )
        self.db.commit()

    def sent_last_24h(self):
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
        return self.db.execute(
            "SELECT COUNT(*) FROM emails WHERE status IN ('accepted','unknown') "
            "AND updated_at >= ?", (since,)
        ).fetchone()[0]

    def all(self):
        return self.db.execute("SELECT * FROM emails ORDER BY updated_at").fetchall()
