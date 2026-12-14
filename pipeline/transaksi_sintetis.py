import argparse
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--jumlah-transaksi",
        type=int,
        default=10000
    )
    parser.add_argument(
        "--jumlah-hari",
        type=int,
        default=30
    )
    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("GeneratorTransaksiUMKM")
        .master("local[*]")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    # 1. Membaca data UMKM
    umkm = spark.read.parquet("data/bronze/umkm_mitra")

    jumlah_umkm = umkm.count()

    if jumlah_umkm == 0:
        raise ValueError("Data umkm_mitra kosong.")

    print(f"Jumlah UMKM tersedia: {jumlah_umkm}")

    # 2. Membuat ID transaksi menggunakan spark.range
    transaksi = (
        spark.range(args.jumlah_transaksi)
        .withColumn(
            "id_trx",
            (F.col("id") + 1).cast("long")
        )
        .drop("id")
    )

    # 3. Menghubungkan transaksi dengan UMKM
    transaksi = (
        transaksi
        .withColumn(
            "nomor_umkm",
            (F.pmod(F.col("id_trx"), F.lit(jumlah_umkm)) + 1)
        )
        .join(
            umkm,
            F.col("nomor_umkm") == F.col("id_umkm"),
            "inner"
        )
        .drop("nomor_umkm")
    )

    # 4. Menentukan tanggal transaksi
    transaksi = transaksi.withColumn(
        "hari_ke",
        F.pmod(F.xxhash64("id_trx"), F.lit(args.jumlah_hari))
    )

    tanggal = F.date_add(
        F.to_date(F.lit("2026-12-01")),
        F.col("hari_ke").cast("int")
    )

    # 5. Membuat pola jam transaksi berdasarkan jenis usaha
    acak_jam = F.rand(seed=42)

    transaksi = transaksi.withColumn(
        "jam_trx",
        F.when(
            F.col("jenis_usaha") == "Kedai kopi",
            F.when(
                acak_jam < 0.45,
                7 + F.floor(F.rand(seed=10) * 3)
            ).when(
                acak_jam < 0.80,
                17 + F.floor(F.rand(seed=20) * 5)
            ).otherwise(
                10 + F.floor(F.rand(seed=30) * 7)
            )
        ).when(
            F.col("jenis_usaha") == "Warung makan",
            F.when(
                acak_jam < 0.60,
                11 + F.floor(F.rand(seed=40) * 3)
            ).otherwise(
                7 + F.floor(F.rand(seed=50) * 12)
            )
        ).otherwise(
            9 + F.floor(F.rand(seed=60) * 11)
        ).cast("int")
    )

    transaksi = transaksi.withColumn(
        "menit_trx",
        F.floor(F.rand(seed=70) * 60).cast("int")
    )

    transaksi = transaksi.withColumn(
        "waktu_trx",
        F.to_timestamp(
            F.concat(
                F.date_format(tanggal, "yyyy-MM-dd"),
                F.lit(" "),
                F.lpad(F.col("jam_trx").cast("string"), 2, "0"),
                F.lit(":"),
                F.lpad(F.col("menit_trx").cast("string"), 2, "0"),
                F.lit(":00")
            )
        )
    )

    # 6. Membuat metode pembayaran
    transaksi = transaksi.withColumn(
        "metode_bayar",
        F.when(F.rand(seed=80) < 0.60, "Tunai")
        .when(F.rand(seed=81) < 0.50, "QRIS")
        .otherwise("Transfer")
    )

    # 7. Menentukan jumlah item dalam keranjang
    transaksi = transaksi.withColumn(
        "jumlah_item",
        (
            2 + F.pmod(F.xxhash64("id_trx"), F.lit(2))
        ).cast("int")
    )

    # 8. Mengembangkan transaksi menjadi rincian item
    item = (
        transaksi
        .withColumn(
            "nomor_item",
            F.explode(
                F.sequence(
                    F.lit(0),
                    F.col("jumlah_item") - 1
                )
            )
        )
    )

    # 9. Menentukan produk berdasarkan jenis usaha
    item = item.withColumn(
        "produk",
        F.when(
            F.col("jenis_usaha") == "Kedai kopi",
            F.when(F.col("nomor_item") == 0, "Kopi susu")
            .when(F.col("nomor_item") == 1, "Roti bakar")
            .otherwise("Pisang goreng")
        ).when(
            F.col("jenis_usaha") == "Warung makan",
            F.when(F.col("nomor_item") == 0, "Nasi putih")
            .when(F.col("nomor_item") == 1, "Ayam goreng")
            .otherwise("Es teh")
        ).when(
            F.col("jenis_usaha") == "Toko roti dan kue",
            F.when(F.col("nomor_item") == 0, "Roti cokelat")
            .when(F.col("nomor_item") == 1, "Donat")
            .otherwise("Roti keju")
        ).when(
            F.col("jenis_usaha") == "Laundry",
            F.when(F.col("nomor_item") == 0, "Cuci pakaian")
            .when(F.col("nomor_item") == 1, "Setrika")
            .otherwise("Cuci express")
        ).when(
            F.col("jenis_usaha") == "Bengkel motor",
            F.when(F.col("nomor_item") == 0, "Oli motor")
            .when(F.col("nomor_item") == 1, "Jasa servis")
            .otherwise("Busi")
        ).when(
            F.col("jenis_usaha") == "Pangkas rambut",
            F.when(F.col("nomor_item") == 0, "Potong rambut")
            .when(F.col("nomor_item") == 1, "Cuci rambut")
            .otherwise("Pomade")
        ).when(
            F.col("jenis_usaha") == "Toko kelontong",
            F.when(F.col("nomor_item") == 0, "Air mineral")
            .when(F.col("nomor_item") == 1, "Mi instan")
            .otherwise("Makanan ringan")
        ).when(
            F.col("jenis_usaha") == "Konter pulsa dan aksesori HP",
            F.when(F.col("nomor_item") == 0, "Pulsa")
            .when(F.col("nomor_item") == 1, "Paket data")
            .otherwise("Kabel charger")
        ).when(
            F.col("jenis_usaha") == "Fotokopi dan percetakan",
            F.when(F.col("nomor_item") == 0, "Fotokopi")
            .when(F.col("nomor_item") == 1, "Cetak dokumen")
            .otherwise("Jilid dokumen")
        ).when(
            F.col("jenis_usaha") == "Katering",
            F.when(F.col("nomor_item") == 0, "Paket nasi")
            .when(F.col("nomor_item") == 1, "Lauk")
            .otherwise("Minuman")
        ).when(
            F.col("jenis_usaha") == "Toko bangunan",
            F.when(F.col("nomor_item") == 0, "Semen")
            .when(F.col("nomor_item") == 1, "Paku")
            .otherwise("Cat")
        ).when(
            F.col("jenis_usaha") == "Toko pakaian",
            F.when(F.col("nomor_item") == 0, "Kaos")
            .when(F.col("nomor_item") == 1, "Celana")
            .otherwise("Aksesori")
        ).otherwise(
            F.when(F.col("nomor_item") == 0, "Produk utama")
            .when(F.col("nomor_item") == 1, "Produk tambahan")
            .otherwise("Produk lainnya")
        )
    )

    # 10. Menentukan harga satuan
    item = item.withColumn(
        "harga_satuan",
        F.when(
            F.col("jenis_usaha") == "Kedai kopi",
            F.when(F.col("nomor_item") == 0, 15000)
            .when(F.col("nomor_item") == 1, 12000)
            .otherwise(8000)
        ).when(
            F.col("jenis_usaha") == "Warung makan",
            F.when(F.col("nomor_item") == 0, 5000)
            .when(F.col("nomor_item") == 1, 12000)
            .otherwise(5000)
        ).when(
            F.col("jenis_usaha") == "Toko roti dan kue",
            F.when(F.col("nomor_item") == 0, 10000)
            .when(F.col("nomor_item") == 1, 8000)
            .otherwise(12000)
        ).otherwise(
            F.when(F.col("nomor_item") == 0, 15000)
            .when(F.col("nomor_item") == 1, 10000)
            .otherwise(8000)
        ).cast("long")
    )

    # 11. Menentukan kuantitas dan subtotal
    item = (
        item
        .withColumn(
            "qty",
            (
                1 + F.pmod(
                    F.xxhash64("id_trx", "nomor_item"),
                    F.lit(2)
                )
            ).cast("int")
        )
        .withColumn(
            "subtotal",
            F.col("qty") * F.col("harga_satuan")
        )
    )

    # 12. Membentuk tabel item_transaksi
    item_transaksi = item.select(
        (
            F.col("id_trx") * 10 + F.col("nomor_item") + 1
        ).alias("id_item"),
        "id_trx",
        "id_umkm",
        "produk",
        "qty",
        "harga_satuan",
        "subtotal"
    )

    # 13. Menghitung total transaksi
    total_transaksi = (
        item_transaksi
        .groupBy("id_trx")
        .agg(F.sum("subtotal").alias("total_asli"))
    )

    # 14. Membentuk tabel transaksi_pos
    transaksi_pos = (
        transaksi
        .join(total_transaksi, "id_trx")
        .withColumn(
            "is_kotor",
            F.pmod(F.xxhash64("id_trx"), F.lit(100)) == 0
        )
        .withColumn(
            "total",
            F.when(
                F.col("is_kotor"),
                -F.col("total_asli")
            ).otherwise(F.col("total_asli"))
        )
        .select(
            "id_trx",
            "id_umkm",
            "waktu_trx",
            "total",
            "metode_bayar",
            "h3_8",
            "jenis_usaha",
            "is_kotor"
        )
    )

    # 15. Menyimpan label data kotor transaksi
    label_kotor = (
        transaksi_pos
        .filter(F.col("is_kotor"))
        .select(
            F.lit("transaksi_pos").alias("nama_tabel"),
            F.col("id_trx").cast("string").alias("id_baris"),
            F.lit("total_transaksi_negatif").alias("alasan"),
            F.to_json(
                F.struct(
                    "id_trx",
                    "id_umkm",
                    "waktu_trx",
                    "total",
                    "metode_bayar"
                )
            ).alias("payload")
        )
    )

    # 16. Menyimpan hasil ke Parquet
    (
        transaksi_pos
        .drop("is_kotor")
        .write
        .mode("overwrite")
        .parquet("data/bronze/transaksi_pos")
    )

    (
        item_transaksi
        .write
        .mode("overwrite")
        .parquet("data/bronze/item_transaksi")
    )

    (
        label_kotor
        .write
        .mode("overwrite")
        .parquet("data/label/kotor_transaksi")
    )

    # 17. Pemeriksaan hasil
    print("Jumlah transaksi:", transaksi_pos.count())
    print("Jumlah item:", item_transaksi.count())
    print("Jumlah data kotor:", label_kotor.count())

    transaksi_pos.drop("is_kotor").show(5, truncate=False)
    item_transaksi.show(5, truncate=False)

    spark.stop()


if __name__ == "__main__":
    main()
    