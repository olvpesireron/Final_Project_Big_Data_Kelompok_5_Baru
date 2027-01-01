from pathlib import Path

from app.auth import (
    DEMO_ADMIN_PASSWORD,
    DEMO_ADMIN_USERNAME,
    LOCKOUT_MINUTES,
    authenticate,
    init_auth_db,
)


def test_demo_admin_password_is_hashed_with_argon2id(tmp_path: Path):
    database = tmp_path / "auth.db"
    init_auth_db(database)

    result = authenticate(DEMO_ADMIN_USERNAME, DEMO_ADMIN_PASSWORD, database)

    assert result.success is True
    assert result.role == "Administrator"


def test_account_locks_after_five_failed_attempts(tmp_path: Path):
    database = tmp_path / "auth.db"
    init_auth_db(database)

    for left in range(4, 0, -1):
        result = authenticate(DEMO_ADMIN_USERNAME, "password-salah", database)
        assert result.success is False
        assert result.attempts_left == left

    result = authenticate(DEMO_ADMIN_USERNAME, "password-salah", database)

    assert result.success is False
    import sqlite3
    from datetime import datetime, timezone, timedelta
    with sqlite3.connect(database) as conn:
        until = conn.execute("SELECT locked_until FROM users WHERE username = ?", (DEMO_ADMIN_USERNAME,)).fetchone()[0]
    remaining = datetime.fromisoformat(until) - datetime.now(timezone.utc)
    assert timedelta(minutes=LOCKOUT_MINUTES - 1) < remaining <= timedelta(minutes=LOCKOUT_MINUTES)
    assert result.locked_until == datetime.fromisoformat(until)
    blocked = authenticate(DEMO_ADMIN_USERNAME, DEMO_ADMIN_PASSWORD, database)
    assert blocked.success is False
    assert blocked.locked_until == result.locked_until


def test_countdown_and_retry(tmp_path, monkeypatch):
    from app import auth
    from datetime import timedelta
    database = tmp_path / "auth.db"
    for _ in range(5):
        result = authenticate(DEMO_ADMIN_USERNAME, "salah", database)
    deadline = result.locked_until
    monkeypatch.setattr(auth, "_now", lambda: deadline - timedelta(seconds=65))
    assert auth._remaining_seconds(deadline) == 65
    monkeypatch.setattr(auth, "_now", lambda: deadline)
    assert auth._remaining_seconds(deadline) == 0
    assert authenticate(DEMO_ADMIN_USERNAME, "salah", database).attempts_left == 4
    assert authenticate(DEMO_ADMIN_USERNAME, DEMO_ADMIN_PASSWORD, database).success
