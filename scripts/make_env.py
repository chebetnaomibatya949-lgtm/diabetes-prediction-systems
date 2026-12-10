"""Creates .env from .env.example (if missing) and sets a random SECRET_KEY."""
import secrets
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
env = root / ".env"
if not env.exists():
    shutil.copy(root / ".env.example", env)
    text = env.read_text(encoding="utf-8").replace("change-this-to-a-long-random-string", secrets.token_hex(32))
    env.write_text(text, encoding="utf-8")
    print("Created .env  -> open it and set your PostgreSQL password in DATABASE_URL.")
else:
    print(".env already exists - leaving it unchanged.")
