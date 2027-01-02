from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import sqlite3

from app import auth


def test_five_demo_accounts_with_hashes(tmp_path):
    db = tmp_path / "auth.db"
    auth.init_auth_db(db)
    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT username, password_hash, role FROM users").fetchall()
    assert len(rows) == 5
    for username, password_hash, role in rows:
        assert password_hash.startswith("$argon2id$")
        assert role == auth.DEMO_ACCOUNTS[username]
        assert auth.authenticate(username, auth.DEMO_ADMIN_PASSWORD, db).success
    auth.init_auth_db(db)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 5


def test_role_matrix_and_guard(monkeypatch):
    now = datetime.now(timezone.utc)
    state = {"authenticated": True, "role": "Lembaga Pembiayaan", "last_activity": now}
    monkeypatch.setattr(auth, "st", SimpleNamespace(session_state=state, warning=lambda _: None))
    assert auth.allowed_pages("Lembaga Pembiayaan") == ["Beranda", "Rencana Usaha Saya"]
    assert not auth.require_role(*auth.ANALYSIS_ROLES)
    assert auth.require_role(*auth.PAGE_ROLES["Rencana Usaha Saya"])
    assert "Rencana Usaha Saya" not in auth.allowed_pages("Administrator")
    assert "Rencana Usaha Saya" not in auth.allowed_pages("Analis Dinas")
    assert "Pipeline dan Kualitas Data" not in auth.allowed_pages("Calon Pengusaha")
    assert "Kalkulator Modal dan BEP" in auth.allowed_pages("Pendamping UMKM")


def test_timeout_and_logout_clear_session(monkeypatch, tmp_path):
    monkeypatch.setenv("TITIKRINTIS_AUTH_DB", str(tmp_path / "auth.db"))
    auth.init_auth_db()
    now = datetime.now(timezone.utc)
    state = {"authenticated": True, "role": "Administrator", "last_activity": now - timedelta(minutes=29), "gold_search": "private"}
    monkeypatch.setattr(auth, "st", SimpleNamespace(session_state=state, warning=lambda _: None))
    monkeypatch.setattr(auth, "_now", lambda: now)
    assert auth.is_logged_in(touch=False)
    assert state["last_activity"] == now - timedelta(minutes=29)
    state["last_activity"] = now - timedelta(minutes=30)
    assert not auth.is_logged_in(touch=False)
    assert state == {}
    state.update(authenticated=True, username="admin", role="Administrator", last_activity=now, finance_candidate=("a", "b"))
    auth.logout()
    assert state == {}


def test_change_password_preserved_on_init(tmp_path, monkeypatch):
    db = tmp_path / "auth.db"
    monkeypatch.setenv("TITIKRINTIS_AUTH_DB", str(db))
    assert auth.change_password("pengusaha", auth.DEMO_ADMIN_PASSWORD, "PasswordBaru2026!").success
    auth.init_auth_db(db)
    assert auth.authenticate("pengusaha", "PasswordBaru2026!", db).success
    assert not auth.authenticate("pengusaha", auth.DEMO_ADMIN_PASSWORD, db).success
