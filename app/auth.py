"""Autentikasi lokal TitikRintis untuk administrator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

try:
    import streamlit as st
except ModuleNotFoundError:  # Memungkinkan pengujian inti autentikasi tanpa UI.
    st = None


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "local" / "titikrintis_auth.db"
SESSION_TIMEOUT_MINUTES = 30
LOCKOUT_MINUTES = 15
MAX_FAILED_ATTEMPTS = 5
DEMO_ADMIN_USERNAME = "admin"
DEMO_ADMIN_PASSWORD = "TitikRintis!2026"

# PasswordHasher memakai varian Argon2id secara bawaan.
PASSWORD_HASHER = PasswordHasher()


@dataclass(frozen=True)
class LoginResult:
    success: bool
    message: str
    username: Optional[str] = None
    role: Optional[str] = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _get_db_path(db_path: Optional[Path | str] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    configured_path = os.getenv("TITIKRINTIS_AUTH_DB")
    return Path(configured_path) if configured_path else DEFAULT_DB_PATH


def _connect(db_path: Optional[Path | str] = None) -> sqlite3.Connection:
    path = _get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def init_auth_db(db_path: Optional[Path | str] = None) -> Path:
    """Siapkan SQLite dan akun demo admin bila belum ada."""
    path = _get_db_path(db_path)
    with _connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                event_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        demo_user = connection.execute(
            "SELECT id FROM users WHERE username = ?", (DEMO_ADMIN_USERNAME,)
        ).fetchone()
        if demo_user is None:
            now = _timestamp(_now())
            connection.execute(
                """
                INSERT INTO users (username, password_hash, role, created_at, updated_at)
                VALUES (?, ?, 'Administrator', ?, ?)
                """,
                (DEMO_ADMIN_USERNAME, PASSWORD_HASHER.hash(DEMO_ADMIN_PASSWORD), now, now),
            )
            connection.execute(
                "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
                (DEMO_ADMIN_USERNAME, "demo_admin_created", now),
            )
    return path


def authenticate(username: str, password: str, db_path: Optional[Path | str] = None) -> LoginResult:
    """Verifikasi kredensial dan kunci akun setelah lima kegagalan."""
    username = username.strip()
    if not username or not password:
        return LoginResult(False, "Username dan password wajib diisi.")

    init_auth_db(db_path)
    now = _now()
    with _connect(db_path) as connection:
        user = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None:
            connection.execute(
                "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
                (username, "login_failed_unknown_user", _timestamp(now)),
            )
            return LoginResult(False, "Username atau password tidak sesuai.")

        locked_until = datetime.fromisoformat(user["locked_until"]) if user["locked_until"] else None
        if locked_until and locked_until > now:
            remaining = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            return LoginResult(False, f"Akun terkunci. Coba lagi dalam sekitar {remaining} menit.")
        if locked_until:
            connection.execute(
                "UPDATE users SET failed_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
                (_timestamp(now), user["id"]),
            )
            user = connection.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()

        try:
            password_ok = PASSWORD_HASHER.verify(user["password_hash"], password)
        except (VerifyMismatchError, InvalidHashError):
            password_ok = False

        if not password_ok:
            attempts = user["failed_attempts"] + 1
            lock_time = None
            message = "Username atau password tidak sesuai."
            if attempts >= MAX_FAILED_ATTEMPTS:
                lock_time = _timestamp(now + timedelta(minutes=LOCKOUT_MINUTES))
                message = f"Akun terkunci selama {LOCKOUT_MINUTES} menit setelah 5 percobaan gagal."
            connection.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?",
                (attempts, lock_time, _timestamp(now), user["id"]),
            )
            connection.execute(
                "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
                (user["username"], "login_failed", _timestamp(now)),
            )
            return LoginResult(False, message)

        if PASSWORD_HASHER.check_needs_rehash(user["password_hash"]):
            connection.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (PASSWORD_HASHER.hash(password), _timestamp(now), user["id"]),
            )
        connection.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
            (_timestamp(now), user["id"]),
        )
        connection.execute(
            "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
            (user["username"], "login_success", _timestamp(now)),
        )
        return LoginResult(True, "Login berhasil.", user["username"], user["role"])


def _clear_session() -> None:
    if st is None:
        return
    for key in ("authenticated", "username", "role", "last_activity"):
        st.session_state.pop(key, None)


def is_logged_in() -> bool:
    if st is None:
        return False
    if not st.session_state.get("authenticated"):
        return False
    last_activity = st.session_state.get("last_activity")
    if not isinstance(last_activity, datetime) or _now() - last_activity > timedelta(minutes=SESSION_TIMEOUT_MINUTES):
        _clear_session()
        return False
    st.session_state.last_activity = _now()
    return True


def is_admin() -> bool:
    return is_logged_in() and st.session_state.get("role") == "Administrator"


def require_admin() -> bool:
    """Tahan isi halaman khusus admin sampai autentikasi berhasil."""
    if is_admin():
        return True
    if st is None:
        return False
    st.warning("Halaman ini khusus Administrator. Silakan login dari sidebar.")
    return False


def render_login_status() -> None:
    """Render formulir login/logout di sidebar Streamlit."""
    if st is None:
        raise RuntimeError("Streamlit belum terpasang. Jalankan: pip install -r requirements.txt")
    init_auth_db()
    if is_logged_in():
        st.sidebar.success(f"Masuk sebagai **{st.session_state.username}** · {st.session_state.role}")
        if st.sidebar.button("Logout", use_container_width=True):
            _clear_session()
            st.rerun()
        return

    st.sidebar.markdown("#### Login Administrator")
    with st.sidebar.form("login_admin_form"):
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")
        submitted = st.form_submit_button("Masuk", use_container_width=True)
    if submitted:
        result = authenticate(username, password)
        if result.success:
            st.session_state.authenticated = True
            st.session_state.username = result.username
            st.session_state.role = result.role
            st.session_state.last_activity = _now()
            st.sidebar.success(result.message)
            st.rerun()
        else:
            st.sidebar.error(result.message)
    st.sidebar.caption("Akun demo tersedia pada panduan pengujian. Gunakan hanya untuk pengembangan lokal.")
