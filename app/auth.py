"""Password sign-in with server-side sessions. Standard library only."""
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response

from app import db

COOKIE = "lr_session"
SESSION_HOURS = 12
ITERATIONS = 240_000
MAX_FAILURES = 5
FAILURE_WINDOW_S = 300

_failures: dict[str, deque] = defaultdict(deque)

DEMO_USERS = [
    ("admin@demo.local", "Demo Admin", "admin", "demo-admin-2026"),
    ("officer@demo.local", "Demo Officer", "officer", "demo-officer-2026"),
]


def demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "1") != "0"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(candidate.hex(), digest)
    except (ValueError, TypeError):
        return False


def validate_password(password: str):
    if len(password) < 10:
        raise HTTPException(422, "Password must be at least 10 characters.")


def seed_users():
    """Create the first accounts. ADMIN_EMAIL/ADMIN_PASSWORD win; otherwise demo accounts in demo mode."""
    with db.tx() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return
        email, password = os.getenv("ADMIN_EMAIL"), os.getenv("ADMIN_PASSWORD")
        accounts = [(email, "Administrator", "admin", password)] if email and password else (DEMO_USERS if demo_mode() else [])
        for email, name, role, password in accounts:
            conn.execute(
                "INSERT INTO users (email, name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (email, name, role, hash_password(password), db.now()),
            )


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def rate_limited(email: str) -> bool:
    q = _failures[email.lower()]
    while q and time.time() - q[0] > FAILURE_WINDOW_S:
        q.popleft()
    return len(q) >= MAX_FAILURES


def record_failure(email: str):
    _failures[email.lower()].append(time.time())


def clear_failures(email: str):
    _failures.pop(email.lower(), None)


def start_session(conn, response: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (_token_hash(token), user_id, db.now(), expires.isoformat(timespec="seconds")),
    )
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now(),))
    response.set_cookie(
        COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
        secure=os.getenv("COOKIE_SECURE", "0") == "1", path="/",
    )


def end_session(conn, request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))
    response.delete_cookie(COOKIE, path="/")


def public_user(row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"], "role": row["role"],
            "active": bool(row["active"]), "created_at": row["created_at"], "last_login_at": row["last_login_at"]}


def current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Sign in to continue.")
    with db.tx() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?",
            (_token_hash(token), db.now()),
        ).fetchone()
    if not row or not row["active"]:
        raise HTTPException(401, "Your session has ended. Sign in again.")
    return public_user(row)


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Only administrators can do this.")
    return user
