import time
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, jsonable

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Simple brute-force protection: 5 wrong passwords -> 10 minute lock for that user and address.
MAX_FAILS, LOCK_SECONDS = 5, 600
_fails = {}


def _key(username):
    return (request.remote_addr or "?", username)


def _locked_for(key):
    rec = _fails.get(key)
    if rec and rec["until"] > time.time():
        return int(rec["until"] - time.time()) // 60 + 1
    return 0


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = get_db().one("SELECT id, username, full_name, role, is_active FROM users WHERE id = %s", (uid,))
    return user if user and user["is_active"] else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        user = current_user()
        if not user:
            return jsonify(error="Authentication required."), 401
        request.user = user
        return fn(*a, **kw)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*a, **kw):
        if request.user["role"] != "admin":
            return jsonify(error="Administrator access required."), 403
        return fn(*a, **kw)
    return wrapper


def check_password_strength(pw):
    if len(pw or "") < 8:
        return "Password must be at least 8 characters."
    return None


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    key = _key(username)
    wait = _locked_for(key)
    if wait:
        return jsonify(error=f"Too many failed attempts. Try again in {wait} minute(s)."), 429
    user = get_db().one("SELECT * FROM users WHERE username = %s", (username,))
    if not user or not user["is_active"] or not check_password_hash(user["password_hash"], data.get("password") or ""):
        rec = _fails.setdefault(key, {"n": 0, "until": 0})
        rec["n"] += 1
        if rec["n"] >= MAX_FAILS:
            rec["n"], rec["until"] = 0, time.time() + LOCK_SECONDS
        return jsonify(error="Invalid username or password."), 401
    _fails.pop(key, None)
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    return jsonify(user={k: user[k] for k in ("id", "username", "full_name", "role")})


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.get("/me")
@login_required
def me():
    return jsonify(user=jsonable(request.user))


@bp.post("/change-password")
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.one("SELECT password_hash FROM users WHERE id = %s", (request.user["id"],))
    if not check_password_hash(row["password_hash"], data.get("current_password") or ""):
        return jsonify(error="Current password is incorrect."), 400
    err = check_password_strength(data.get("new_password"))
    if err:
        return jsonify(error=err), 400
    db.execute("UPDATE users SET password_hash = %s WHERE id = %s",
               (generate_password_hash(data["new_password"]), request.user["id"]))
    return jsonify(ok=True)


def hash_password(pw):
    return generate_password_hash(pw)
