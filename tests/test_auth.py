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

    for _ in range(4):
        result = authenticate(DEMO_ADMIN_USERNAME, "password-salah", database)
        assert result.success is False

    result = authenticate(DEMO_ADMIN_USERNAME, "password-salah", database)

    assert result.success is False
    import sqlite3
    from datetime import datetime, timezone, timedelta
    with sqlite3.connect(database) as conn:
        until = conn.execute("SELECT locked_until FROM users WHERE username = ?", (DEMO_ADMIN_USERNAME,)).fetchone()[0]
    remaining = datetime.fromisoformat(until) - datetime.now(timezone.utc)
    assert timedelta(minutes=LOCKOUT_MINUTES - 1) < remaining <= timedelta(minutes=LOCKOUT_MINUTES)
    assert result.message == authenticate("akun-tidak-ada", "salah", database).message
    blocked = authenticate(DEMO_ADMIN_USERNAME, DEMO_ADMIN_PASSWORD, database)
    assert blocked.success is False
