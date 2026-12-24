from datetime import datetime

import pytest

pytest.importorskip("pyspark")
from pyspark.sql import SparkSession

from pipeline.gold.rekomendasi import buat_keranjang, cari_aturan


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").appName("uji")
         .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    yield s
    s.stop()


def data(spark, keranjang, total=1000):
    waktu = datetime(2026, 12, 1, 8, 0)
    trx = [(i, "Kedai kopi", total, waktu) for i in range(len(keranjang))]
    item = [(i, p) for i, k in enumerate(keranjang) for p in k]
    return (spark.createDataFrame(item, "id_trx long, produk string"),
            spark.createDataFrame(
                trx, "id_trx long, jenis_usaha string, total long, "
                     "waktu_trx timestamp"))


def test_pasangan_yang_berkaitan_ditemukan(spark):
    k = [["Kopi", "Roti"]] * 4 + [["Teh"]] * 4 + [["Kopi"], ["Roti"]]
    hasil = cari_aturan(buat_keranjang(*data(spark, k))).collect()
    assert any(r.antecedent == ["Kopi"] and r.consequent == ["Roti"]
               for r in hasil)
    for r in hasil:
        assert r.lift > 1
        assert 0 < r.support <= 1 and 0 < r.confidence <= 1
        assert r.n_keranjang == 10


def test_keranjang_seragam_tidak_menghasilkan_aturan(spark):
    k = [["Kopi", "Roti"]] * 10
    assert cari_aturan(buat_keranjang(*data(spark, k))).count() == 0


def test_transaksi_negatif_dibuang(spark):
    item, trx = data(spark, [["Kopi"]], total=-1000)
    assert buat_keranjang(item, trx).count() == 0