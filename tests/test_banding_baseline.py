import pytest

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("h3")

from pipeline.gold.banding_baseline import banding, laporan
from pipeline.gold.skor_ringkas import bangun_skor


def tulis(con, folder, sql):
    folder.mkdir()
    con.execute(f"COPY (SELECT * FROM {sql}) TO "
                f"'{(folder / 'x.parquet').as_posix()}'")


@pytest.fixture
def data(tmp_path):
    db = str(tmp_path / "uji.duckdb")
    with duckdb.connect(db) as con:
        tulis(con, tmp_path / "silver_wilayah_h3",
              "(VALUES ('a','P'), ('b','P'), ('c','Q')) t(h3_res8, h3_res6)")
        tulis(con, tmp_path / "silver_osm_usaha_h3",
              "(VALUES ('a','Kedai kopi'), ('a','Kedai kopi'), ('b','Laundry'),"
              " ('c','Laundry')) t(h3_res8, kategori_umkm)")
        tulis(con, tmp_path / "silver_h3_usaha_agregat",
              "(VALUES ('a','Kedai kopi',2), ('b','Laundry',1), "
              "('c','Laundry',1)) t(h3_res8, kategori_umkm, jumlah_usaha)")
        bangun_skor(con, str(tmp_path))
    return db, tmp_path


def test_hasil_sama_dan_laporan_terisi(data):
    db, silver = data
    h = banding(db, str(silver))
    assert len(h["r_metode"]) == len(h["r_titik"]) == 3
    assert set(h["top_metode"]) == {"P", "Q"}
    assert "Baseline" in laporan(h)


def test_data_titik_berbeda_terdeteksi(data):
    db, silver = data
    file = silver / "silver_osm_usaha_h3" / "x.parquet"
    with duckdb.connect() as con:
        con.execute("COPY (SELECT 'c' AS h3_res8, 'Kedai kopi' AS "
                    f"kategori_umkm) TO '{file.as_posix()}'")
    with pytest.raises(ValueError):
        banding(db, str(silver))


def test_data_titik_tidak_ada(data):
    db, silver = data
    (silver / "silver_osm_usaha_h3" / "x.parquet").unlink()
    with pytest.raises(FileNotFoundError):
        banding(db, str(silver))
