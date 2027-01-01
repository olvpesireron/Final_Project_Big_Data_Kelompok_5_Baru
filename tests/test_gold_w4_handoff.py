"""Periksa file resmi #68 tanpa menulis ke database."""
from pathlib import Path

import duckdb
import pytest


def test_gold_w4_handoff():
    path = Path(__file__).resolve().parents[1] / "dist" / "gold_p3_keuangan.duckdb"
    if not path.is_file():
        pytest.skip("File Gold #68 belum diunduh.")
    with duckdb.connect(str(path), read_only=True) as db:
        expected = {"gold_aturan_produk": 108, "gold_produk_awal": 43,
                    "gold_rekomendasi": 2208, "gold_sel_h3": 184,
                    "gold_sensitivitas": 96, "gold_skor_peluang_ringkas": 132}
        missing = set(expected) - {r[0] for r in db.execute("SHOW TABLES").fetchall()}
        if missing and "gold_produk_awal" in missing and "gold_aturan_produk" in missing:
            pytest.skip("Database masih versi lama. Unduh Gold #68 dari Chello.")
        assert not missing, f"Gold #68 belum lengkap. Tabel yang kurang: {sorted(missing)}"
        for table, count in expected.items():
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count, table
        rows = db.execute("""
            SELECT jenis_usaha, h3_8 FROM gold_rekomendasi
            WHERE modal_awal <= 30000000 AND kategori_minat = 'kuliner'
              AND kabupaten = 'Kota Bandung'
            ORDER BY skor DESC NULLS LAST, h3_8, jenis_usaha LIMIT 5
        """).fetchall()
        assert len(rows) == 5 and rows[0] == ("Katering", "888c1479e1fffff")
        assert db.execute("""
            SELECT produk FROM gold_produk_awal WHERE jenis_usaha = 'Katering'
            ORDER BY peringkat LIMIT 3
        """).fetchall() == [("Lauk",), ("Paket nasi",), ("Minuman",)]
