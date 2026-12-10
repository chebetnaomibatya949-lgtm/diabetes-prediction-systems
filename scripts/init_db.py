"""Create the PostgreSQL database (if needed), the tables, and the first admin user.
Safe to run more than once."""
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import Config  # noqa: E402
from app.db import Conn, create_schema, is_sqlite  # noqa: E402
from app.auth import hash_password  # noqa: E402


def ensure_database(url):
    """Create the database only if it does not exist yet. Hosted databases (e.g. Railway)
    already exist and may not allow connecting to the 'postgres' maintenance database."""
    import psycopg2
    try:
        psycopg2.connect(url).close()
        print("Database connection OK.")
        return
    except psycopg2.OperationalError as exc:
        if "does not exist" not in str(exc):
            raise
    parsed = urlparse(url)
    dbname = parsed.path.lstrip("/")
    conn = psycopg2.connect(url.replace("/" + dbname, "/postgres", 1))
    conn.autocommit = True
    conn.cursor().execute(f'CREATE DATABASE "{dbname}"')
    conn.close()
    print(f"Created database '{dbname}'.")


def init(url=None, admin_user=None, admin_pass=None):
    url = url or Config.DATABASE_URL
    if Config.ON_CLOUD and (admin_pass or Config.ADMIN_PASSWORD) == "Admin@12345":
        raise SystemExit("Set ADMIN_PASSWORD (a strong password) in the hosting environment variables first.")
    if not is_sqlite(url):
        ensure_database(url)
    conn = Conn(url)
    create_schema(conn)
    username = (admin_user or Config.ADMIN_USERNAME).lower()
    if not conn.one("SELECT id FROM users WHERE username = %s", (username,)):
        conn.insert("INSERT INTO users (username, full_name, password_hash, role) VALUES (%s,%s,%s,'admin')",
                    (username, "System Administrator", hash_password(admin_pass or Config.ADMIN_PASSWORD)))
        conn.commit()
        print(f"Created administrator account '{username}'.")
    else:
        print(f"Administrator '{username}' already exists.")
    conn.close()
    print("Database ready.")


if __name__ == "__main__":
    try:
        init()
    except Exception as exc:
        print(f"\nERROR: {exc}\n\nCheck that PostgreSQL is running and DATABASE_URL in your .env file is correct.")
        sys.exit(1)
