import math

import pytest

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("h3")

from pipeline.gold.skor_ringkas import TABEL, bangun_skor


@pytest.fixture
def con(tmp_path):
    db = duckdb.connect()
    isi = {
        "silver_wilayah_h3":
            "(VALUES ('a','P'), ('b','P'), ('c','Q')) t(h3_res8, h3_res6)",
        "silver_h3_usaha_agregat":
            "(VALUES ('a','Kedai kopi',3), ('b','Kedai kopi',1), "
            "('b','Laundry',2)) t(h3_res8, kategori_umkm, jumlah_usaha)",
    }
    for nama, sql in isi.items():
        (tmp_path / nama).mkdir()
        db.execute(f"COPY (SELECT * FROM {sql}) TO "
                   f"'{(tmp_path / nama / 'x.parquet').as_posix()}'")
    db.execute("CREATE TABLE gold_sensitivitas AS SELECT 1 AS x")
    bangun_skor(db, str(tmp_path))
    yield db
    db.close()


def ambil(con, level, wilayah, jenis):
    return con.execute(
        f"SELECT n_sel, n_pesaing, skor FROM {TABEL} "
        "WHERE level=? AND wilayah=? AND jenis_usaha=?",
        [level, wilayah, jenis]).fetchone()


def test_hitungan_res6(con):
    n_sel, n, skor = ambil(con, "res6", "P", "Kedai kopi")
    assert (n_sel, n) == (2, 4)
    # A = 6/2, C = 4/2, wilayah teramai sehingga ln(1+A)/maks = 1
    assert math.isclose(skor, 100 / 3)


def test_jumlah_pesaing_sama_di_tiap_level(con):
    hasil = con.execute(
        f"SELECT level, sum(n_pesaing) FROM {TABEL} GROUP BY 1").fetchall()
    assert dict(hasil) == {"res6": 6, "kabupaten": 6}


def test_skor_dalam_rentang_dan_pesaing_menurunkan_skor(con):
    assert con.execute(f"SELECT count(*) FROM {TABEL} "
                       "WHERE skor < 0 OR skor > 100").fetchone()[0] == 0
    assert (ambil(con, "res6", "P", "Kedai kopi")[2]
            < ambil(con, "res6", "P", "Laundry")[2])


def test_wilayah_tanpa_usaha_tetap_ada_dengan_skor_nol(con):
    assert ambil(con, "res6", "Q", "Kedai kopi") == (1, 0, 0)


def test_tabel_lain_tidak_berubah(con):
    assert con.execute("SELECT x FROM gold_sensitivitas").fetchall() == [(1,)]
