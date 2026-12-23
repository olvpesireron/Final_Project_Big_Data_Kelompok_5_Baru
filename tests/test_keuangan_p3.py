"""Pengujian tambahan issue #45 dan #46, tidak mengubah tes P2."""
import csv
import math

import pytest

from pipeline.gold.keuangan import bep, tiga_skenario, sensitivitas
from pipeline.gold.sensitivitas_gold import analisis_sensitivitas, bangun_sensitivitas

KOPI = dict(biaya_tetap=9_000_000, harga=18_000, biaya_var=7_000,
            modal=60_000_000, q=1_500)
SEWA = 4_000_000


@pytest.mark.parametrize("skenario,q,laba,payback", [
    ("pesimis", 1050, 2_550_000, 60_000_000 / 2_550_000),
    ("realistis", 1500, 7_500_000, 8),
    ("optimis", 1800, 10_800_000, 60_000_000 / 10_800_000),
])
def test_tiga_skenario_cocok_hitungan_manual(skenario, q, laba, payback):
    r = tiga_skenario(**KOPI)[skenario]
    assert r["bep_unit"] == pytest.approx(9_000_000 / 11_000)
    assert r["bep_rp"] == pytest.approx(9_000_000 / 11_000 * 18_000)
    assert r["laba"] == pytest.approx(11_000 * q - 9_000_000)
    assert r["laba"] == pytest.approx(laba)
    assert r["balik_modal_bulan"] == pytest.approx(payback)


def test_laba_skenario_rugi_dan_untung():
    s = tiga_skenario(**{**KOPI, "q": 1000})
    assert s["pesimis"]["laba"] == pytest.approx(-1_300_000)
    assert s["pesimis"]["balik_modal_bulan"] is None
    assert s["pesimis"]["catatan"] == "belum balik modal"
    assert s["realistis"]["balik_modal_bulan"] == pytest.approx(30)
    assert s["optimis"]["laba"] == pytest.approx(4_200_000)


def test_q_nol_semua_skenario_belum_balik_modal():
    for r in tiga_skenario(**{**KOPI, "q": 0}).values():
        assert r["laba"] == -9_000_000
        assert r["balik_modal_bulan"] is None
        assert r["catatan"] == "belum balik modal"


def test_tepat_bep_bukan_sudah_balik_modal():
    r = bep(1000, 20, 10, 2000, 100)
    assert r["bep_unit"] == 100
    assert r["laba"] == 0
    assert r["balik_modal_bulan"] is None


def test_margin_tidak_positif_tetap_kontrak_lama():
    r = tiga_skenario(**{**KOPI, "harga": 7000})
    for v in r.values():
        assert v["bep_unit"] is None
        assert v["laba"] is None
        assert v["balik_modal_bulan"] is None


def test_api_sensitivitas_p2_tetap_enam_baris():
    assert len(sensitivitas(**KOPI, sewa=SEWA)) == 6


def test_empat_variabel_delapan_skenario():
    rows = analisis_sensitivitas(**KOPI, sewa=SEWA)
    assert len(rows) == 8
    assert {(r["variabel"], r["perubahan_persen"]) for r in rows} == {
        (v, p) for v in ("harga", "penjualan", "sewa", "biaya_var")
        for p in (-10, 10)
    }


@pytest.mark.parametrize("variabel,persen,delta_laba", [
    ("harga", -10, -2_700_000), ("harga", 10, 2_700_000),
    ("penjualan", -10, -1_650_000), ("penjualan", 10, 1_650_000),
    ("sewa", -10, 400_000), ("sewa", 10, -400_000),
    ("biaya_var", -10, 1_050_000), ("biaya_var", 10, -1_050_000),
])
def test_sensitivitas_cocok_hitungan_manual(variabel, persen, delta_laba):
    r = next(x for x in analisis_sensitivitas(**KOPI, sewa=SEWA)
             if x["variabel"] == variabel and x["perubahan_persen"] == persen)
    laba = 7_500_000 + delta_laba
    assert r["laba_baseline"] == pytest.approx(7_500_000)
    assert r["laba_realistis"] == pytest.approx(laba)
    assert r["delta_laba"] == pytest.approx(delta_laba)
    assert r["balik_modal_realistis"] == pytest.approx(60_000_000 / laba)
    assert r["delta_balik_modal"] == pytest.approx(60_000_000 / laba - 8)
    if variabel == "penjualan":
        assert r["q_skenario"] == pytest.approx(1500 * (1 + persen / 100))
    else:
        assert r["q_skenario"] == 1500


def test_margin_negatif_laba_rugi_payback_null():
    # Penurunan harga 10% menghasilkan harga < biaya variabel.
    r = next(x for x in analisis_sensitivitas(1000, 100, 95, 2000, 100, 500)
             if x["variabel"] == "harga" and x["perubahan_persen"] == -10)
    assert r["laba_realistis"] == -1500
    assert r["bep_unit"] is None
    assert r["balik_modal_realistis"] is None
    assert r["delta_balik_modal"] is None


def test_delta_payback_null_bila_baseline_rugi():
    r = next(x for x in analisis_sensitivitas(1000, 20, 10, 2000, 95, 500)
             if x["variabel"] == "harga" and x["perubahan_persen"] == 10)
    assert r["laba_baseline"] == -50
    assert r["balik_modal_baseline"] is None
    assert r["laba_realistis"] == pytest.approx(140)
    assert r["balik_modal_realistis"] > 0
    assert r["delta_balik_modal"] is None


@pytest.mark.parametrize("update", [
    {"q": -1}, {"harga": 0}, {"biaya_var": math.inf},
    {"sewa": 10_000_000}, {"persen": 100},
])
def test_input_tidak_valid(update):
    with pytest.raises(ValueError):
        analisis_sensitivitas(**{**KOPI, "sewa": SEWA, **update})


@pytest.fixture
def sample_gold(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "input.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute("""
            CREATE TABLE gold_rekomendasi AS SELECT * FROM (
              VALUES ('a','Kedai kopi','Kota Bandung',60000000,9000000,18000,7000,1000),
              ('b','Kedai kopi','Kota Bandung',60000000,9000000,18000,7000,2000)
            ) AS t(h3_8,jenis_usaha,kabupaten,modal_awal,biaya_tetap,harga,biaya_var,q_realistis)
        """)
    csv_path = tmp_path / "biaya.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["jenis_usaha", "komponen", "nilai", "sumber"])
        komponen = {
            "modal_peralatan": 60_000_000, "modal_renovasi": 0,
            "modal_stok_awal": 0, "modal_izin": 0,
            "biaya_tetap_sewa": SEWA, "biaya_tetap_gaji": 5_000_000,
            "biaya_tetap_listrik": 0, "biaya_tetap_air": 0,
            "biaya_tetap_internet": 0, "harga_jual_rata_rata": 18_000,
            "biaya_variabel_per_unit": 7_000,
        }
        for k, v in komponen.items():
            w.writerow(["Kedai kopi", k, v, "fixture"])
    return path, csv_path


def test_tabel_gold_ambil_median_dan_input_utuh(sample_gold, tmp_path):
    import duckdb
    path, csv_path = sample_gold
    output = tmp_path / "output.duckdb"
    sebelum = path.read_bytes()
    assert bangun_sensitivitas(path, output, csv_path) == 8
    assert path.read_bytes() == sebelum
    with duckdb.connect(str(output), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM gold_rekomendasi").fetchone()[0] == 2
        assert db.execute("SELECT DISTINCT q_baseline,n_sel FROM gold_sensitivitas").fetchall() == [(1500.0, 2)]
        assert db.execute("SELECT count(*) FROM gold_sensitivitas").fetchone()[0] == 8


def test_biaya_gold_dan_csv_berbeda_ditolak(sample_gold, tmp_path):
    import duckdb
    path, csv_path = sample_gold
    with duckdb.connect(str(path)) as db:
        db.execute("UPDATE gold_rekomendasi SET biaya_tetap=1")
    output = tmp_path / "invalid.duckdb"
    with pytest.raises(ValueError, match="Biaya Gold berbeda"):
        bangun_sensitivitas(path, output, csv_path)
    assert not output.exists()


def test_tidak_menimpa_db_existing(sample_gold, tmp_path):
    path, csv_path = sample_gold
    with pytest.raises(FileExistsError):
        bangun_sensitivitas(path, path, csv_path)


@pytest.mark.parametrize("nilai_sql", ["NULL", "-1", "'NaN'::DOUBLE"])
def test_q_kandidat_tidak_valid_ditolak(sample_gold, tmp_path, nilai_sql):
    import duckdb
    path, csv_path = sample_gold
    with duckdb.connect(str(path)) as db:
        db.execute("ALTER TABLE gold_rekomendasi ALTER COLUMN q_realistis TYPE DOUBLE")
        db.execute("UPDATE gold_rekomendasi SET q_realistis=" + nilai_sql + " WHERE h3_8='a'")
    output = tmp_path / "invalid_q.duckdb"
    with pytest.raises(ValueError, match="Q kandidat"):
        bangun_sensitivitas(path, output, csv_path)
    assert not output.exists()
