"""#47: aturan produk yang sering dibeli bersama (FP-Growth) per jenis usaha."""
import argparse
from functools import reduce

from pyspark.ml.fpm import FPGrowth
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

# Nama harus sama dengan yang dipakai pipeline/sintetis.py
JENIS_USAHA = [
    "Warung makan", "Kedai kopi", "Toko kelontong", "Laundry",
    "Bengkel motor", "Konter pulsa dan aksesori HP",
    "Fotokopi dan percetakan", "Pangkas rambut", "Toko roti dan kue",
    "Katering", "Toko bangunan", "Toko pakaian",
]


def buat_keranjang(item: DataFrame, trx: DataFrame) -> DataFrame:
    """Satu baris per struk valid: id_trx, jenis_usaha, items."""
    valid = (
        trx.where((F.col("total") >= 0)
                  & (F.col("waktu_trx") <= F.current_timestamp()))
        .select("id_trx", F.when(F.col("jenis_usaha") == "Konter pulsa dan aksesori",
                                  "Konter pulsa dan aksesori HP").otherwise(F.col("jenis_usaha")).alias("jenis_usaha"))
        .dropDuplicates(["id_trx"])
    )
    return (
        item.where(F.col("produk").isNotNull() & (F.trim("produk") != ""))
        .join(valid, "id_trx")
        .groupBy("id_trx", "jenis_usaha")
        .agg(F.collect_set("produk").alias("items"))
    )


def produk_awal(item: DataFrame, keranjang: DataFrame) -> DataFrame:
    """Hitung struk unik per produk dan rata-rata harga satuan sintetis."""
    urutan = Window.partitionBy("jenis_usaha").orderBy(F.desc("frekuensi"), "produk")
    return (
        item.withColumn("produk", F.trim("produk"))
        .where(F.col("produk") != "")
        .join(keranjang.select("id_trx", "jenis_usaha"), "id_trx")
        .groupBy("jenis_usaha", "produk")
        .agg(F.countDistinct("id_trx").alias("frekuensi"),
             F.avg(F.when(F.col("harga_satuan") >= 0, F.col("harga_satuan"))).alias("harga_rata_rata"))
        .withColumn("peringkat", F.row_number().over(urutan))
        .select("jenis_usaha", "produk", "peringkat", "frekuensi", "harga_rata_rata")
    )


def cari_aturan(keranjang: DataFrame, min_support=0.01,
                min_confidence=0.2) -> DataFrame:
    """Jalankan FP-Growth per jenis usaha, simpan hanya lift > 1."""
    hasil = []
    for jenis in JENIS_USAHA:
        data = keranjang.where(F.col("jenis_usaha") == jenis).cache()
        n = data.count()
        print(f"{jenis}: {n} keranjang")
        if n == 0:
            continue
        model = FPGrowth(itemsCol="items", minSupport=min_support,
                         minConfidence=min_confidence).fit(data)
        hasil.append(model.associationRules.select(
            F.lit(jenis).alias("jenis_usaha"),
            "antecedent", "consequent", "support", "confidence", "lift",
            F.lit(n).cast("long").alias("n_keranjang"),
        ))
    if not hasil:
        raise ValueError("Tidak ada keranjang untuk dianalisis.")
    # toleransi kecil agar lift = 1 tidak lolos karena pembulatan
    return reduce(DataFrame.unionByName, hasil).where(F.col("lift") > 1 + 1e-9)


def muat_ke_duckdb(folder_parquet: str, path_db: str) -> None:
    """Hanya mengganti tabel gold_aturan_produk; tabel lain tidak disentuh."""
    import duckdb

    with duckdb.connect(path_db) as con:
        con.execute(
            "CREATE OR REPLACE TABLE gold_aturan_produk AS "
            "SELECT jenis_usaha, antecedent, consequent, support, "
            "confidence, lift, n_keranjang FROM read_parquet(?)",
            [f"{folder_parquet}/*.parquet"],
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--item", default="data/bronze/item_transaksi")
    p.add_argument("--transaksi", default="data/bronze/transaksi_pos")
    p.add_argument("--output", default="data/gold/gold_aturan_produk")
    p.add_argument("--produk-awal", help="Folder keluaran Parquet frekuensi dan harga produk")
    p.add_argument("--duckdb", help="path gold.duckdb (opsional)")
    p.add_argument("--min-support", type=float, default=0.01)
    p.add_argument("--min-confidence", type=float, default=0.2)
    a = p.parse_args()

    spark = (SparkSession.builder.appName("FPGrowthTitikRintis")
             .config("spark.sql.shuffle.partitions", "8").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    item = spark.read.parquet(a.item)
    keranjang = buat_keranjang(item, spark.read.parquet(a.transaksi))
    if a.produk_awal:
        produk_awal(item, keranjang).write.mode("errorifexists").parquet(a.produk_awal)
    aturan = cari_aturan(keranjang, a.min_support, a.min_confidence)
    aturan.write.mode("overwrite").parquet(a.output)

    tersimpan = spark.read.parquet(a.output)
    jumlah = tersimpan.count()
    print("Jumlah aturan (lift > 1):", jumlah)
    if jumlah == 0:
        print("PERINGATAN: kosong. Cek variasi isi keranjang di data.")
    tersimpan.show(10, truncate=False)
    if a.duckdb:
        muat_ke_duckdb(a.output, a.duckdb)
    spark.stop()


if __name__ == "__main__":
    main()
