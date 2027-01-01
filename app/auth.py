"""Autentikasi lokal TitikRintis untuk lima role."""

from __future__ import annotations

from dataclasses import dataclass
from contextlib import closing, contextmanager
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
DEMO_ACCOUNTS = {
    "admin": "Administrator",
    "pengusaha": "Calon Pengusaha",
    "pendamping": "Pendamping UMKM",
    "analis": "Analis Dinas",
    "pembiayaan": "Lembaga Pembiayaan",
}
ROLES = tuple(DEMO_ACCOUNTS.values())
ANALYSIS_ROLES = ROLES[:4]
PAGE_ROLES = {
    "Beranda": ROLES,
    "Wizard Rekomendasi": ANALYSIS_ROLES,
    "Peta Peluang": ANALYSIS_ROLES,
    "Produk dan Harga": ANALYSIS_ROLES,
    "Kalkulator Modal dan BEP": ANALYSIS_ROLES,
    "Rencana Usaha Saya": ("Calon Pengusaha", "Pendamping UMKM", "Lembaga Pembiayaan"),
    "Pemantauan Wilayah": ("Administrator", "Analis Dinas"),
    "Pipeline dan Kualitas Data": ("Administrator",),
}

# PasswordHasher memakai varian Argon2id secara bawaan.
PASSWORD_HASHER = PasswordHasher()


@dataclass(frozen=True)
class LoginResult:
    success: bool
    message: str
    username: Optional[str] = None
    role: Optional[str] = None
    attempts_left: Optional[int] = None
    locked_until: Optional[datetime] = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _get_db_path(db_path: Optional[Path | str] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    configured_path = os.getenv("TITIKRINTIS_AUTH_DB")
    return Path(configured_path) if configured_path else DEFAULT_DB_PATH


@contextmanager
def _connect(db_path: Optional[Path | str] = None):
    path = _get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            yield connection


def init_auth_db(db_path: Optional[Path | str] = None) -> Path:
    """Tambahkan akun demo yang belum ada, termasuk pada database W2."""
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
        for username, role in DEMO_ACCOUNTS.items():
            if connection.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                continue
            now = _timestamp(_now())
            created = connection.execute(
                """
                INSERT OR IGNORE INTO users (username, password_hash, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, PASSWORD_HASHER.hash(DEMO_ADMIN_PASSWORD), role, now, now),
            )
            if created.rowcount:
                connection.execute(
                    "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
                    (username, "demo_account_created", now),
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
            connection.execute("INSERT INTO audit_log(username,event_type,created_at) VALUES (?,?,?)",
                               (user["username"], "login_blocked", _timestamp(now)))
            return LoginResult(False, "Akun terkunci sementara.", locked_until=locked_until)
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
                connection.execute("INSERT INTO audit_log(username,event_type,created_at) VALUES (?,?,?)",
                                   (user["username"], "account_locked", _timestamp(now)))
            connection.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?",
                (attempts, lock_time, _timestamp(now), user["id"]),
            )
            connection.execute(
                "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
                (user["username"], "login_failed", _timestamp(now)),
            )
            if lock_time:
                return LoginResult(False, "Akun terkunci sementara.", locked_until=datetime.fromisoformat(lock_time))
            return LoginResult(False, message, attempts_left=MAX_FAILED_ATTEMPTS - attempts)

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
    st.session_state.clear()


def is_logged_in(*, touch: bool = True) -> bool:
    if st is None:
        return False
    if not st.session_state.get("authenticated"):
        return False
    last_activity = st.session_state.get("last_activity")
    if st.session_state.get("role") not in ROLES or not isinstance(last_activity, datetime) or _now() - last_activity >= timedelta(minutes=SESSION_TIMEOUT_MINUTES):
        _clear_session()
        return False
    if touch:
        st.session_state.last_activity = _now()
    return True


def is_admin() -> bool:
    return is_logged_in(touch=False) and st.session_state.get("role") == "Administrator"


def allowed_pages(role: str) -> list[str]:
    return [page for page, roles in PAGE_ROLES.items() if role in roles]


def require_role(*roles: str) -> bool:
    """Periksa sesi dan role sebelum menjalankan konten yang dilindungi."""
    if is_logged_in(touch=False) and st.session_state.get("role") in roles:
        return True
    if st is not None:
        st.warning("Akses ditolak. Halaman ini tidak tersedia untuk akun Anda.")
    return False


def require_admin() -> bool:
    """Tahan isi halaman khusus admin sampai autentikasi berhasil."""
    return require_role("Administrator")


def logout() -> None:
    if st is not None and st.session_state.get("username"):
        with _connect() as conn:
            conn.execute("INSERT INTO audit_log(username,event_type,created_at) VALUES (?,?,?)",
                         (st.session_state["username"], "logout", _timestamp(_now())))
    _clear_session()


def read_audit():
    if not is_admin():
        raise PermissionError("Log hanya tersedia bagi administrator.")
    with _connect() as db:
        return [dict(r) for r in db.execute(
            "SELECT created_at,username,event_type FROM audit_log ORDER BY id DESC LIMIT 100")]


def change_password(username: str, current_password: str, new_password: str) -> LoginResult:
    """Ganti password pengguna yang terautentikasi."""
    if len(new_password) < 8:
        return LoginResult(False, "Password baru minimal 8 karakter.")
    result = authenticate(username, current_password)
    if not result.success:
        return result
    now = _timestamp(_now())
    with _connect() as connection:
        connection.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE username = ?",
            (PASSWORD_HASHER.hash(new_password), now, username),
        )
        connection.execute(
            "INSERT INTO audit_log (username, event_type, created_at) VALUES (?, ?, ?)",
            (username, "password_changed", now),
        )
    return LoginResult(True, "Password berhasil diubah.")


if st is not None:
    @st.fragment(run_every="15s")
    def monitor_session() -> None:
        """Periksa timeout tanpa memperpanjang waktu aktivitas."""
        if not is_logged_in(touch=False):
            st.rerun(scope="app")


def _remaining_seconds(deadline: datetime) -> int:
    from math import ceil
    return max(0, ceil((deadline - _now()).total_seconds()))


if st is not None:
    @st.fragment(run_every=1)
    def _lock_countdown(deadline: datetime) -> None:
        seconds = _remaining_seconds(deadline)
        if not seconds:
            st.session_state.pop("login_deadline", None)
            st.session_state.login_unlocked = True
            st.rerun()
        minutes, seconds = divmod(seconds, 60)
        st.error(
            f"**Akun terkunci selama {LOCKOUT_MINUTES} menit** karena {MAX_FAILED_ATTEMPTS} kali gagal masuk.  "
            f"\nSilakan coba lagi dalam **{minutes:02d}:{seconds:02d}**."
        )


def render_login_page() -> None:
    """Tampilkan halaman masuk penuh sebelum pengguna mengakses aplikasi."""
    if st is None:
        raise RuntimeError("Streamlit belum terpasang. Jalankan: pip install -r requirements.txt")

    init_auth_db()
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] { display: none; }
        .stApp:has(.login-page) {
            background:
                radial-gradient(ellipse at 12% 18%, #ffdbe8, transparent 45%),
                radial-gradient(ellipse at 92% 14%, #dcd4ff, transparent 47%),
                radial-gradient(ellipse at 92% 88%, #cfebff, transparent 48%),
                radial-gradient(ellipse at 12% 95%, #d7f4e2, transparent 44%),
                linear-gradient(140deg, #fff0d8, #fff9ea 52%, #f5e7fc);
        }
        .stApp:has(.login-page) [data-testid="stHeader"] { background: transparent; }
        .stApp:has(.login-page) .block-container {
            max-width: 560px; padding: clamp(3rem, 8vh, 6rem) 1.25rem 2rem;
        }
        .login-page { text-align: center; padding: 0 0 .65rem; }
        .login-mark {
            align-items: center; background: linear-gradient(135deg, #8C80C8, #6DB7A1);
            border-radius: 18px; box-shadow: 0 12px 28px rgba(110, 106, 164, .24);
            color: white; display: inline-flex; font-size: 1.55rem; height: 58px;
            justify-content: center; margin-bottom: 1rem; width: 58px;
        }
        .login-kicker { color: #746AA9; font-size: .75rem; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
        .login-title { color: #26354A; font-size: clamp(2rem, 4vw, 3.15rem); font-weight: 800; letter-spacing: -.045em; margin: .35rem 0 .55rem; }
        .login-subtitle { color: #68758A; font-size: 1rem; margin: 0 auto; max-width: 470px; }
        .login-note { color: #505c73; font-size: .82rem; line-height: 1.55; text-align: center; }
        .st-key-login_card {
            background: linear-gradient(#fff, #fff) padding-box,
                linear-gradient(90deg, #fac8dc, #ffe1a8, #bbe9d3, #bcdfff, #d9c6ff) border-box;
            color: #26354a;
            border: 3px solid transparent;
            border-radius: 24px;
            box-shadow: 0 18px 48px rgba(67, 79, 115, .16);
            padding: clamp(1rem, 4vw, 2rem);
        }
        .st-key-login_card [data-testid="stForm"] { border: 0; padding: 0; }
        .st-key-login_card [data-testid="stFormSubmitButton"] button {
            background: #584489; color: white; border: 0;
            border-radius: 12px; min-height: 46px; font-weight: 700;
        }
        .st-key-login_card [data-testid="stFormSubmitButton"] button:hover {
            background: #493372; color: white;
        }
        </style>
        <div class="login-page">
          <div class="login-mark">✦</div>
          <div class="login-kicker">TitikRintis · Platform UMKM</div>
          <div class="login-title">Mulai dari titik yang tepat.</div>
          <p class="login-subtitle">Masuk untuk mengelola data peluang usaha dan memantau kualitas rekomendasi secara aman.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="login_card"):
        with st.container():
            st.markdown("#### Masuk ke TitikRintis")
            st.caption("Masuk dengan akun sesuai peran yang diberikan.")
            with st.form("login_page_form"):
                username = st.text_input("Username", placeholder="Masukkan username")
                password = st.text_input("Password", type="password", placeholder="Masukkan password")
                submitted = st.form_submit_button("Masuk ke aplikasi", use_container_width=True)
            deadline = st.session_state.get("login_deadline")
            if submitted:
                result = authenticate(username, password)
                if result.success:
                    st.session_state.pop("login_deadline", None)
                    st.session_state.pop("login_failures", None)
                    st.session_state.authenticated = True
                    st.session_state.username = result.username
                    st.session_state.role = result.role
                    st.session_state.last_activity = _now()
                    st.rerun()
                if result.locked_until:
                    deadline = result.locked_until
                elif result.attempts_left is not None or result.message == "Username atau password tidak sesuai.":
                    # Berikan umpan balik serupa untuk nama yang tidak dikenal.
                    failures = st.session_state.setdefault("login_failures", {})
                    key = username.strip().casefold()
                    previous, until = failures.get(key, (0, None))
                    if until and until <= _now():
                        previous, until = 0, None
                    left = result.attempts_left if result.attempts_left is not None else MAX_FAILED_ATTEMPTS - previous - 1
                    if left <= 0:
                        deadline = until or _now() + timedelta(minutes=LOCKOUT_MINUTES)
                    else:
                        deadline = None
                        st.warning(
                            f"{result.message} **Sisa kesempatan: {left} kali.**  "
                            f"\nSetelah {MAX_FAILED_ATTEMPTS} kali gagal, akun akan terkunci selama {LOCKOUT_MINUTES} menit."
                        )
                    failures[key] = (MAX_FAILED_ATTEMPTS - left, deadline)
                else:
                    st.error(result.message)
                st.session_state.login_deadline = deadline
            elif st.session_state.pop("login_unlocked", False):
                st.success("Waktu tunggu selesai. Silakan masuk kembali.")
            if deadline:
                _lock_countdown(deadline)
            st.markdown(
                "<p class='login-note'>🔒 Password dilindungi dengan Argon2id. Sesi berakhir otomatis setelah 30 menit tidak aktif.</p>",
                unsafe_allow_html=True,
            )

    st.markdown(
        "<p class='login-note'>TitikRintis menggunakan data untuk membantu pengambilan keputusan, bukan menjamin keuntungan usaha.</p>",
        unsafe_allow_html=True,
    )


def render_login_status() -> None:
    """Render status pengguna dan logout di sidebar setelah login."""
    if st is None:
        raise RuntimeError("Streamlit belum terpasang. Jalankan: pip install -r requirements.txt")
    if not is_logged_in(touch=False):
        return
    if st.sidebar.button("Logout", use_container_width=True):
        logout()
        st.rerun()
    with st.sidebar.expander("Ganti password"):
        with st.form("change_password", clear_on_submit=True):
            current = st.text_input("Password saat ini", type="password")
            new = st.text_input("Password baru", type="password")
            confirm = st.text_input("Ulangi password baru", type="password")
            submitted = st.form_submit_button("Simpan password")
        if submitted and is_logged_in(touch=False):
            if new != confirm:
                st.error("Password baru dan konfirmasi tidak sama.")
            else:
                result = change_password(st.session_state.username, current, new)
                if result.success:
                    st.success(result.message)
                else:
                    st.error(result.message)
