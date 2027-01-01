"""Uji kontrak adapter dengan artefak handoff P3 lokal (read-only)."""

from pathlib import Path

import pytest

from app import data


def test_gold_p3_handoff(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "PRODUCT_DB_PATH", tmp_path / "tanpa_p4.duckdb")
    path = Path(__file__).resolve().parents[1] / "dist" / "gold_p3_keuangan.duckdb"
    if not path.is_file():
        pytest.skip("Artefak Gold P3 belum disalin ke dist")
    assert data.get_db_path() == path
    with data.get_connection() as conn:
        assert conn.execute("SELECT current_setting('access_mode')").fetchone()[0] == "read_only"
        assert conn.execute("SELECT count(*) FROM gold_rekomendasi").fetchone()[0] == 2208
        assert conn.execute("SELECT count(*) FROM gold_sel_h3").fetchone()[0] == 184
        assert conn.execute("SELECT count(*) FROM gold_sensitivitas").fetchone()[0] == 96
    candidates = data.get_finance_candidates()
    row = candidates.iloc[0]
    sensitivity = data.get_sensitivity(row["jenis_usaha"], row["kabupaten"])
    assert len(sensitivity) == 8
    assert set(sensitivity["variabel"]) == {"harga", "penjualan", "sewa", "biaya_var"}
    assert set(sensitivity["perubahan_persen"]) == {-10, 10}
