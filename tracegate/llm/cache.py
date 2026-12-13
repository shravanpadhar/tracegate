"""Content-addressed LLM cache and daily usage counters: Neon tables, or local SQLite."""
import hashlib
import json
import sqlite3
from pathlib import Path

from ..config import ROOT, Settings

MODES = ("off", "record", "replay", "replay-first")


def cache_key(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class SqliteStore:
    def __init__(self, path: Path | str | None = None):
        path = Path(path or ROOT / ".cache" / "llm.sqlite")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS llm_cache (key TEXT PRIMARY KEY, provider TEXT, "
                        "model TEXT, response TEXT, hits INTEGER DEFAULT 0)")
        self.db.execute("CREATE TABLE IF NOT EXISTS provider_usage (day TEXT, provider TEXT, model TEXT, "
                        "calls INTEGER DEFAULT 0, PRIMARY KEY (day, provider, model))")

    def get(self, key: str) -> dict | None:
        row = self.db.execute("SELECT response FROM llm_cache WHERE key = ?", (key,)).fetchone()
        if not row:
            return None
        self.db.execute("UPDATE llm_cache SET hits = hits + 1 WHERE key = ?", (key,))
        return json.loads(row[0])

    def put(self, key: str, provider: str, model: str, response: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO llm_cache (key, provider, model, response) VALUES (?,?,?,?)",
                        (key, provider, model, json.dumps(response)))

    def used(self, day: str, provider: str) -> int:
        sql = "SELECT COALESCE(SUM(calls), 0) FROM provider_usage WHERE day = ? AND provider = ?"
        return self.db.execute(sql, (day, provider)).fetchone()[0]

    def add_use(self, day: str, provider: str, model: str) -> None:
        self.db.execute("INSERT INTO provider_usage VALUES (?,?,?,1) ON CONFLICT (day, provider, model) "
                        "DO UPDATE SET calls = calls + 1", (day, provider, model))


class PostgresStore:
    def __init__(self, url: str):
        from ..store import db

        self.url = url
        self.conn = db.connect(url)

    def _execute(self, sql: str, params: tuple):
        import psycopg

        from ..store import db

        try:
            return self.conn.execute(sql, params)
        except psycopg.OperationalError:  # Neon closes idle connections
            self.conn = db.connect(self.url)
            return self.conn.execute(sql, params)

    def get(self, key: str) -> dict | None:
        sql = "UPDATE llm_cache SET hits = hits + 1 WHERE key = %s RETURNING response"
        row = self._execute(sql, (key,)).fetchone()
        return row[0] if row else None

    def put(self, key: str, provider: str, model: str, response: dict) -> None:
        self._execute("INSERT INTO llm_cache (key, provider, model, response) VALUES (%s,%s,%s,%s) "
                      "ON CONFLICT (key) DO UPDATE SET response = EXCLUDED.response, created_at = now()",
                      (key, provider, model, json.dumps(response)))

    def used(self, day: str, provider: str) -> int:
        sql = "SELECT COALESCE(SUM(calls), 0) FROM provider_usage WHERE day = %s AND provider = %s"
        return self._execute(sql, (day, provider)).fetchone()[0]

    def add_use(self, day: str, provider: str, model: str) -> None:
        self._execute("INSERT INTO provider_usage (day, provider, model, calls) VALUES (%s,%s,%s,1) "
                      "ON CONFLICT (day, provider, model) DO UPDATE SET calls = provider_usage.calls + 1",
                      (day, provider, model))


def open_store(settings: Settings):
    return PostgresStore(settings.db_url) if settings.db_url else SqliteStore()
