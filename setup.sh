#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python scripts/make_env.py
echo "Edit .env (PostgreSQL password) now if needed, then press Enter"; read -r _
./venv/bin/python scripts/init_db.py
./venv/bin/python ml/train_model.py
echo "Setup complete. Start with ./run.sh"
