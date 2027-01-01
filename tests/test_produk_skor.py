"""Uji impor dengan data kecil terpisah dari hasil Colab tim."""
import duckdb
import pytest

from app import data
from pipeline.gold.integrasi_produk import gabung, cek_skor


def test_integrasi_parquet_dan_skor(tmp_path, monkeypatch):
    source = tmp_path / "awal.duckdb"
    output = tmp_path / "baru.duckdb"
    rules = tmp_path / "aturan.parquet"
    with duckdb.connect(str(source)) as db:
        db.execute("""CREATE TABLE gold_rekomendasi AS SELECT '888c144c81fffff' h3_8,
                      'Kedai kopi' jenis_usaha, 50.0 skor, 1 n_pesaing_sekitar""")
        db.execute("CREATE TABLE gold_sensitivitas AS SELECT 42 AS acuan")
        db.execute("""COPY (SELECT 'Kedai kopi' jenis_usaha, ['Kopi'] antecedent,
                      ['Roti'] consequent, 0.25 AS support, 0.5 AS confidence,
                      1.25 AS lift, 100 n_keranjang) TO ? (FORMAT PARQUET)""", [str(rules)])
    gabung(source, output, rules)
    with duckdb.connect(str(source), read_only=True) as db:
        assert ("gold_aturan_produk",) not in db.execute("SHOW TABLES").fetchall()
    with duckdb.connect(str(output), read_only=True) as db:
        assert db.execute("SELECT acuan FROM gold_sensitivitas").fetchone() == (42,)
        assert cek_skor(db) == 1
    monkeypatch.setattr(data, "DB_PATH", output)
    products, pairs = data.get_products("Kedai kopi")
    assert not products.empty and list(pairs.iloc[0]["consequent"]) == ["Roti"]
    assert data.get_products("Laundry")[1].empty
    with pytest.raises(FileExistsError):
        gabung(source, output, rules)


def test_tolak_skor_yang_tidak_sesuai(tmp_path):
    with duckdb.connect() as db:
        db.execute("""CREATE TABLE gold_rekomendasi AS SELECT '888c144c81fffff' h3_8,
                      'Kedai kopi' jenis_usaha, 90.0 skor, 1 n_pesaing_sekitar""")
        with pytest.raises(ValueError, match="Skor"):
            cek_skor(db)
