import pytest

duckdb = pytest.importorskip("duckdb")

from pipeline.gold.serah_terima import catatan, siapkan


def buat(tmp_path, dengan_aturan=True):
    db = tmp_path / "masuk.duckdb"
    with duckdb.connect(str(db)) as con:
        con.execute("""
            CREATE TABLE gold_rekomendasi AS SELECT * FROM (VALUES
              ('a','Kec','Konter pulsa dan aksesori','ritel','Kota Bandung',
               50.0, 20000000, 1.0, 1.0, NULL::DOUBLE, 2.0, 1.0),
              ('b','Kec','Konter pulsa dan aksesori','ritel','Kota Bandung',
               90.0, 40000000, 1.0, 1.0, 3.0, 2.0, 1.0))
            t(h3_8, kecamatan, jenis_usaha, kategori_minat, kabupaten, skor,
              modal_awal, laba_realistis, bep_unit, balik_modal_pesimis,
              balik_modal_realistis, balik_modal_optimis)""")
        con.execute("CREATE TABLE gold_sensitivitas AS SELECT 1 AS x")
        if dengan_aturan:
            con.execute("CREATE TABLE gold_aturan_produk AS SELECT "
                        "'Konter pulsa dan aksesori HP' AS jenis_usaha")
        for nama, sql in {
            "item": "SELECT * FROM (VALUES (1,'Pulsa',10), (1,'Casing',20), "
                    "(2,'Pulsa',30), (3,'Buang',1)) t(id_trx,produk,harga_satuan)",
            "trx": "SELECT i AS id_trx, 'Konter pulsa dan aksesori HP' AS "
                   "jenis_usaha, CASE WHEN i = 3 THEN -1 ELSE 1 END AS total, "
                   "TIMESTAMP '2026-12-01' AS waktu_trx FROM range(1,4) t(i)",
        }.items():
            (tmp_path / nama).mkdir()
            con.execute(f"COPY ({sql}) TO "
                        f"'{(tmp_path / nama / 'x.parquet').as_posix()}'")
    return db


def jalankan(tmp_path, db):
    keluar = tmp_path / "dist" / "gold.duckdb"
    siapkan(db, keluar, tmp_path / "item", tmp_path / "trx")
    return keluar


def test_produk_dan_nama_seragam(tmp_path):
    keluar = jalankan(tmp_path, buat(tmp_path))
    with duckdb.connect(str(keluar), read_only=True) as con:
        assert con.execute(
            "SELECT produk, peringkat, frekuensi, harga_rata_rata "
            "FROM gold_produk_awal ORDER BY peringkat").fetchall() == [
                ("Pulsa", 1, 2, 20.0), ("Casing", 2, 1, 20.0)]
        assert con.execute("SELECT jenis_usaha FROM gold_aturan_produk"
                           ).fetchone()[0] == "Konter pulsa dan aksesori"


def test_contoh_pencarian_menyaring_modal(tmp_path):
    teks = catatan(jalankan(tmp_path, buat(tmp_path)), minat="ritel")
    assert "Hasil: 1 baris" in teks
    assert "40000000" not in teks
    assert "Pulsa, Casing" in teks


def test_gagal_bila_tabel_kurang(tmp_path):
    db = buat(tmp_path, dengan_aturan=False)
    with pytest.raises(ValueError):
        jalankan(tmp_path, db)
    assert not (tmp_path / "dist" / "gold.duckdb").exists()
