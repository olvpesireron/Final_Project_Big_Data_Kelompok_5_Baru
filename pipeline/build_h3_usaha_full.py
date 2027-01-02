import argparse
import time
from pathlib import Path

import h3
from pyspark.sql import SparkSession, functions as F, types as T


ROOT = Path(__file__).resolve().parent.parent


def parse_args():
    parser = argparse.ArgumentParser(
        description="Membangun H3 usaha Full dari Silver Full."
    )

    parser.add_argument(
        "--mode",
        choices=["local", "cluster"],
        default="local",
        help="Mode Spark: local atau cluster.",
    )

    parser.add_argument(
        "--input",
        default=str(ROOT / "data/silver/full/silver_usaha_full"),
        help="Direktori input Silver Usaha Full.",
    )

    parser.add_argument(
        "--output",
        default=str(ROOT / "data/silver/full/silver_usaha_h3_full"),
        help="Direktori output H3 Usaha Full.",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Izinkan penggantian output yang sudah ada.",
    )

    return parser.parse_args()


def buat_spark(mode):
    builder = (
        SparkSession.builder
        .appName("TitikRintis-Build-H3-Usaha-Full")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.shuffle.partitions", "8")
    )

    if mode == "local":
        builder = builder.master("local[*]")

    return builder.getOrCreate()


@F.udf(T.StringType())
def buat_h3_res8(lat, lon):
    if lat is None or lon is None:
        return None

    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None

    return h3.latlng_to_cell(float(lat), float(lon), 8)


@F.udf(T.StringType())
def buat_h3_res6(cell):
    if cell is None:
        return None

    return h3.cell_to_parent(cell, 6)


def main():
    args = parse_args()
    mulai = time.perf_counter()

    input_path = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    print("=" * 72)
    print("TITIKRINTIS - BUILD H3 USAHA FULL")
    print("=" * 72)
    print("Mode   :", args.mode)
    print("Input  :", input_path)
    print("Output :", output_path)

    if not input_path.is_dir():
        raise FileNotFoundError(
            f"Input Silver Usaha Full tidak ditemukan: {input_path}"
        )

    if output_path.exists() and not args.overwrite:
        raise FileExistsError(
            f"Output sudah ada: {output_path}. "
            "Gunakan --overwrite jika ingin menggantinya."
        )

    spark = buat_spark(args.mode)
    spark.sparkContext.setLogLevel("WARN")

    try:
        df = spark.read.parquet(str(input_path))

        kolom_wajib = {
            "osm_id",
            "nama",
            "kategori_umkm",
            "lat",
            "lon",
        }

        kolom_hilang = kolom_wajib - set(df.columns)

        if kolom_hilang:
            raise ValueError(
                f"Kolom wajib tidak ditemukan: {sorted(kolom_hilang)}"
            )

        jumlah_sumber = df.count()

        print("\nJumlah sumber:", f"{jumlah_sumber:,}")

        hasil = (
            df
            .withColumn(
                "h3_res8",
                buat_h3_res8(
                    F.col("lat"),
                    F.col("lon"),
                ),
            )
            .withColumn(
                "h3_res6",
                buat_h3_res6(F.col("h3_res8")),
            )
        )

        ringkasan = hasil.agg(
            F.count("*").alias("jumlah"),
            F.sum(
                F.col("h3_res8").isNull().cast("long")
            ).alias("h3_res8_null"),
            F.sum(
                F.col("h3_res6").isNull().cast("long")
            ).alias("h3_res6_null"),
        ).first()

        jumlah_hasil = ringkasan["jumlah"]
        h3_res8_null = ringkasan["h3_res8_null"] or 0
        h3_res6_null = ringkasan["h3_res6_null"] or 0

        print("\n========== VALIDASI H3 ==========")
        print("Jumlah hasil :", f"{jumlah_hasil:,}")
        print("H3 res8 null :", f"{h3_res8_null:,}")
        print("H3 res6 null :", f"{h3_res6_null:,}")

        if jumlah_sumber != jumlah_hasil:
            raise ValueError(
                "Jumlah baris hasil berbeda dari jumlah sumber."
            )

        if h3_res8_null > 0 or h3_res6_null > 0:
            raise ValueError(
                "Ditemukan H3 null. Periksa koordinat sumber."
            )

        unik_res8 = hasil.select("h3_res8").distinct().count()
        unik_res6 = hasil.select("h3_res6").distinct().count()

        print("Sel H3 res8 unik:", f"{unik_res8:,}")
        print("Sel H3 res6 unik:", f"{unik_res6:,}")

        print("\n========== CONTOH HASIL ==========")
        hasil.select(
            "osm_id",
            "nama",
            "kategori_umkm",
            "h3_res8",
            "h3_res6",
        ).show(10, truncate=False)

        if output_path.exists():
            import shutil
            shutil.rmtree(output_path)

        print("\n[WRITE] Menulis H3 Usaha Full...")
        hasil.write.mode("errorifexists").parquet(
            str(output_path)
        )

        print("[OK] Output berhasil ditulis.")

        print("\n========== HASIL AKHIR ==========")
        print("Jumlah usaha :", f"{jumlah_hasil:,}")
        print("Sel res8      :", f"{unik_res8:,}")
        print("Sel res6      :", f"{unik_res6:,}")
        print("Output        :", output_path)
        print("Durasi        :", f"{time.perf_counter() - mulai:.2f} detik")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
