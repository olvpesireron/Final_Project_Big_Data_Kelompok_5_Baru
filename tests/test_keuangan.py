import pytest
from pipeline.gold.keuangan import bep, tiga_skenario, sensitivitas

# Contoh kedai kopi dari soal: biaya tetap Rp9 juta, harga Rp18.000,
# biaya variabel Rp7.000, modal Rp60 juta, Q 1.500 gelas per bulan.
KOPI = dict(biaya_tetap=9_000_000, harga=18_000, biaya_var=7_000,
            modal=60_000_000, q=1_500)


def test_bep_kedai_kopi_cocok_hitungan_manual():
    r = bep(**KOPI)
    assert r["bep_unit"] == pytest.approx(818.18, abs=0.01)
    assert r["bep_rp"] == pytest.approx(818.18 * 18_000, rel=1e-4)
    assert r["laba"] == 7_500_000
    assert r["balik_modal_bulan"] == pytest.approx(8.0)


def test_belum_balik_modal_bukan_angka_negatif():
    # Q kecil: margin x Q < biaya tetap, jadi laba negatif
    r = bep(**{**KOPI, "q": 500})
    assert r["laba"] < 0
    assert r["balik_modal_bulan"] is None
    assert r["catatan"] == "belum balik modal"


def test_harga_di_bawah_biaya_variabel():
    r = bep(**{**KOPI, "harga": 6_000})
    assert r["bep_unit"] is None and r["laba"] is None
    assert r["balik_modal_bulan"] is None
    assert r["catatan"] == "harga di bawah biaya variabel"


def test_tiga_skenario_urut_pesimis_ke_optimis():
    s = tiga_skenario(**KOPI)
    assert s["pesimis"]["laba"] < s["realistis"]["laba"] < s["optimis"]["laba"]
    assert s["realistis"]["balik_modal_bulan"] == pytest.approx(8.0)


def test_sensitivitas_enam_baris():
    rows = sensitivitas(**KOPI, sewa=4_000_000)
    assert len(rows) == 6
    harga_naik = next(r for r in rows if r["variabel"] == "harga" and r["perubahan_persen"] == 10)
    assert harga_naik["balik_modal_realistis"] < 8.0
