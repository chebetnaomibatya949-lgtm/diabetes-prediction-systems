"""Thin database layer. PostgreSQL (psycopg2) is the real target; SQLite is
supported only so the automated tests can run without a database server."""
from pathlib import Path
from flask import g, current_app

SCHEMA = Path(__file__).with_name("schema.sql")


def is_sqlite(url):
    return url.startswith("sqlite")


def _sqlite_path(url):
    return url.replace("sqlite:///", "", 1)


class Conn:
    def __init__(self, url):
        self.sqlite = is_sqlite(url)
        if self.sqlite:
            import sqlite3
            self.raw = sqlite3.connect(_sqlite_path(url), check_same_thread=False)
            self.raw.row_factory = sqlite3.Row
            self.raw.execute("PRAGMA foreign_keys = ON")
        else:
            import psycopg2
            from psycopg2.extras import RealDictCursor
            self.raw = psycopg2.connect(url, cursor_factory=RealDictCursor)

    def _sql(self, sql):
        return sql.replace("%s", "?") if self.sqlite else sql

    def _cursor(self):
        return self.raw.cursor()

    def query(self, sql, params=()):
        cur = self._cursor()
        cur.execute(self._sql(sql), params)
        rows = [dict(r) for r in cur.fetchall()]
        cur.close()
        return rows

    def one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        cur = self._cursor()
        cur.execute(self._sql(sql), params)
        cur.close()

    def insert(self, sql, params=()):
        """INSERT ... RETURNING id -> new id."""
        cur = self._cursor()
        cur.execute(self._sql(sql + " RETURNING id"), params)
        new_id = cur.fetchone()["id"]
        cur.close()
        return new_id

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()


def get_db():
    if "db" not in g:
        g.db = Conn(current_app.config["DATABASE_URL"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def create_schema(conn):
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if conn.sqlite else "SERIAL PRIMARY KEY"
    script = SCHEMA.read_text(encoding="utf-8").replace("{PK}", pk)
    for stmt in script.split(";"):
        if stmt.strip():
            conn.execute(stmt)
    conn.commit()


def jsonable(row):
    """Convert dates/timestamps/bools to JSON-friendly values."""
    if row is None:
        return None
    out = {}
    for k, v in row.items():
        if hasattr(v, "isoformat"):
            v = v.isoformat(sep=" ") if hasattr(v, "hour") else v.isoformat()
            v = v[:19] if len(v) > 19 and " " in v else v
        out[k] = v
    return out
