"""Run before the web server starts on a host such as Railway:
creates tables + first admin (safe to repeat) and trains the model if it is missing."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import Config  # noqa: E402
from scripts.init_db import init  # noqa: E402

if Config.ON_CLOUD and ("localhost" in Config.DATABASE_URL or "127.0.0.1" in Config.DATABASE_URL):
    raise SystemExit("DATABASE_URL is not set. In Railway add a PostgreSQL database, then set the variable "
                     "DATABASE_URL = ${{Postgres.DATABASE_URL}} on this service.")
init()
if not Path(Config.MODEL_PATH).exists():
    print("Training the prediction model (first start only)...")
    subprocess.check_call([sys.executable, str(ROOT / "ml" / "train_model.py")])
print("Ready.")
