from pathlib import Path

from pyspark.sql import SparkSession, functions as F


INPUT_PATH = "data/bronze/transaksi_pos"
OUTPUT_PATH = "data/silver/hasil_full/silver_streaming_omzet_jam_full"


def main():
    output = Path(OUTPUT_PATH)

    if output.exists():
        raise FileExistsError(
            f"Output sudah ada, tidak akan ditimpa: {OUTPUT_PATH}"
        )

    spark = (
        SparkSession.builder
        .appName("build_agregat_omzet_full")
        .getOrCreate()
    )

    try:
        print("========== MEMBACA TRANSAKSI FULL ==========")
        trx = spark.read.parquet(INPUT_PATH)

        required = {
            "id_trx",
            "waktu_trx",
            "total",
            "h3_8",
            "jenis_usaha",
        }
        missing = required - set(trx.columns)

        if missing:
            raise ValueError(f"Kolom wajib tidak tersedia: {sorted(missing)}")

        total_sumber = trx.count()
        omzet_sumber = trx.agg(
            F.sum("total").alias("omzet")
        ).first()["omzet"]

        print(f"Jumlah transaksi sumber: {total_sumber}")
        print(f"Total omzet sumber: {omzet_sumber}")

        nulls = trx.select(
            *[
                F.sum(
                    F.when(F.col(c).isNull(), 1).otherwise(0)
                ).alias(c)
                for c in ["id_trx", "waktu_trx", "total", "h3_8", "jenis_usaha"]
            ]
        ).first().asDict()

        if any(value != 0 for value in nulls.values()):
            raise ValueError(f"Ditemukan nilai NULL pada kolom wajib: {nulls}")

        agregat = (
            trx.groupBy(
                F.window("waktu_trx", "1 hour"),
                "h3_8",
                "jenis_usaha",
            )
            .agg(
                F.count("*").alias("jumlah_transaksi"),
                F.sum("total").alias("omzet"),
            )
        )

        print("========== MENYIMPAN AGREGAT ==========")
        agregat.write.mode("errorifexists").parquet(OUTPUT_PATH)

        hasil = spark.read.parquet(OUTPUT_PATH)

        ringkasan = hasil.agg(
            F.count("*").alias("jumlah_grup_agregat"),
            F.sum("jumlah_transaksi").alias("total_transaksi"),
            F.sum("omzet").alias("total_omzet"),
        ).first()

        duplikat = (
            hasil.groupBy("window", "h3_8", "jenis_usaha")
            .count()
            .filter(F.col("count") > 1)
            .count()
        )

        print("========== HASIL VALIDASI ==========")
        print(f"Jumlah grup agregat : {ringkasan['jumlah_grup_agregat']}")
        print(f"Jumlah transaksi    : {ringkasan['total_transaksi']}")
        print(f"Total omzet         : {ringkasan['total_omzet']}")
        print(f"Kunci duplikat      : {duplikat}")

        if ringkasan["total_transaksi"] != total_sumber:
            raise ValueError("Jumlah transaksi agregat tidak sama dengan sumber.")

        if ringkasan["total_omzet"] != omzet_sumber:
            raise ValueError("Total omzet agregat tidak sama dengan sumber.")

        if duplikat != 0:
            raise ValueError("Ditemukan kunci agregat duplikat.")

        print("========== BUILD BERHASIL ==========")
        print(f"Output: {OUTPUT_PATH}")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
