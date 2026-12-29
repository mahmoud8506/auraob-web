"""Staff sign-in for AuraOB web.

Passwords are stored as PBKDF2-SHA256 with a random per-user salt, never as
plain text and never in the page. Sessions live in this process's memory only,
so a restart signs everyone out; nothing about a session is written to the
database and nothing is written to the repo.
"""
import hashlib
import hmac
import os
import secrets
import threading
import time

ROUNDS = 120_000
SESSION_HOURS = 12

_sessions = {}          # token -> {"user_id": int, "expires": float}
_lock = threading.Lock()
_ctx = threading.local()   # the signed-in user for the request being served


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), ROUNDS)
    return dk.hex(), salt


def verify_password(password, stored_hash, salt):
    if not stored_hash or not salt:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), ROUNDS)
    return hmac.compare_digest(dk.hex(), stored_hash)


def new_session(ref, kind="staff"):
    """ref is a staff_users id for staff, a patient_accounts id for a patient."""
    token = secrets.token_urlsafe(32)
    with _lock:
        _sessions[token] = {"ref": ref, "kind": kind, "expires": time.time() + SESSION_HOURS * 3600}
    return token


def session_ref(token, kind="staff"):
    """Return the signed-in id for a live session of that kind, or None."""
    if not token:
        return None
    with _lock:
        s = _sessions.get(token)
        if not s:
            return None
        if s["expires"] < time.time():
            _sessions.pop(token, None)
            return None
        if s.get("kind", "staff") != kind:
            return None
        return s["ref"]


def session_user(token):
    return session_ref(token, "staff")


def drop_session(token):
    with _lock:
        _sessions.pop(token, None)


def set_current(user):
    _ctx.user = user


def current():
    return getattr(_ctx, "user", None)


def set_patient(account):
    _ctx.patient = account


def current_patient():
    return getattr(_ctx, "patient", None)
