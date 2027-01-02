import sys
from pathlib import Path
from types import SimpleNamespace
import sqlite3

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import auth
import rencana


@pytest.fixture
def login(tmp_path, monkeypatch):
    path = tmp_path / "auth.db"
    monkeypatch.setenv("TITIKRINTIS_AUTH_DB", str(path))
    state = {}
    ui = SimpleNamespace(session_state=state)
    monkeypatch.setattr(auth, "st", ui)
    monkeypatch.setattr(rencana, "st", ui)
    auth.init_auth_db()
    with sqlite3.connect(path) as db:
        for original in ("pengusaha", "pendamping", "pembiayaan"):
            db.execute("""INSERT INTO users(username,password_hash,role,created_at,updated_at)
                SELECT username || '2',password_hash,role,created_at,updated_at FROM users WHERE username=?""", (original,))

    def use(name):
        state.update(authenticated=True, username=name, role=auth.DEMO_ACCOUNTS[name.rstrip("2")], last_activity=auth._now())
    rencana.init_plans()
    use("pengusaha")
    return use


@pytest.mark.parametrize("account", ["pengusaha2", "pendamping", "pembiayaan", "admin", "analis"])
def test_private_plan(login, account):
    pid = rencana.save_plan("Usaha privat", {"modal": 123})
    login(account)
    if account in ("admin", "analis"):
        with pytest.raises(PermissionError):
            rencana.visible_plans(pid)
    else:
        assert not rencana.visible_plans(pid)
        assert not rencana.visible_plans()
    with pytest.raises(PermissionError):
        rencana.share(pid, "pendamping")


@pytest.mark.parametrize("account", ["pendamping", "analis", "pembiayaan", "admin"])
def test_save_only_owner(login, account):
    login(account)
    with pytest.raises(PermissionError):
        rencana.save_plan("Ditolak", {})


@pytest.mark.parametrize("recipient", ["admin", "analis", "pengusaha2", "asing"])
def test_invalid_recipient(login, recipient):
    pid = rencana.save_plan("Rencana", {})
    with pytest.raises(PermissionError):
        rencana.share(pid, recipient)


@pytest.mark.parametrize("account,reply", [("pendamping", "Tinjau sewa"), ("pembiayaan", "Layak")])
def test_share_revoke_and_audit(login, account, reply):
    pid = rencana.save_plan("Uji", {"modal": 500})
    rencana.share(pid, account)
    login(account + "2")
    assert not rencana.visible_plans(pid)
    with pytest.raises(PermissionError):
        rencana.respond(pid, reply)
    login(account)
    assert rencana.visible_plans(pid)[0]["isi"]["modal"] == 500
    rencana.respond(pid, reply)
    with pytest.raises(PermissionError):
        auth.read_audit()
    login("pengusaha")
    assert reply in tuple(rencana.visible_plans(pid)[0]["akses"][0])
    rencana.share(pid, account, revoke=True)
    login(account)
    assert not rencana.visible_plans(pid)
    with pytest.raises(PermissionError):
        rencana.respond(pid, reply)
    login("admin")
    events = [r["event_type"] for r in auth.read_audit()]
    for action in ("plan_saved", "plan_shared", "plan_opened", "plan_revoked"):
        assert any(event.startswith(action + ":") for event in events)
    assert all(reply not in event for event in events)
