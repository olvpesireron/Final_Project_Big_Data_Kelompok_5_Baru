import argparse
import time
from pathlib import Path

from pyspark.sql import SparkSession, functions as F


ROOT = Path(__file__).resolve().parent.parent


def parse_args():
    parser = argparse.ArgumentParser(
        description="Agregasi H3 resolusi 6 untuk data Full."
    )

    parser.add_argument(
        "--mode",
        choices=["local", "cluster"],
        default="local",
    )

    parser.add_argument(
        "--input",
        default=str(ROOT / "data/silver/full/silver_usaha_h3_full"),
    )

    parser.add_argument(
        "--output",
        default=str(
            ROOT / "data/silver/full/silver_h3_res6_usaha_agregat_full"
        ),
    )

    return parser.parse_args()


def buat_spark(mode):
    builder = (
        SparkSession.builder
        .appName("TitikRintis-Agregasi-H3-Res6-Full")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.shuffle.partitions", "8")
    )

    if mode == "local":
        builder = builder.master("local[*]")

    return builder.getOrCreate()


def main():
    args = parse_args()
    mulai = time.perf_counter()

    input_path = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    print("=" * 72)
    print("TITIKRINTIS - AGREGASI H3 RESOLUSI 6 FULL")
    print("=" * 72)
    print("Mode   :", args.mode)
    print("Input  :", input_path)
    print("Output :", output_path)

    if not input_path.is_dir():
        raise FileNotFoundError(
            f"Input tidak ditemukan: {input_path}"
        )

    if output_path.exists():
        raise FileExistsError(
            f"Output sudah ada: {output_path}. "
            "Tidak akan menimpa data."
        )

    spark = buat_spark(args.mode)
    spark.sparkContext.setLogLevel("WARN")

    try:
        df = spark.read.parquet(str(input_path))

        kolom_wajib = {"osm_id", "h3_res6", "kategori_umkm"}
        kolom_hilang = kolom_wajib - set(df.columns)

        if kolom_hilang:
            raise ValueError(
                f"Kolom wajib tidak ditemukan: {sorted(kolom_hilang)}"
            )

        # Validasi H3 res6
        h3_null = df.filter(
            F.col("h3_res6").isNull()
        ).count()

        if h3_null:
            raise ValueError(
                f"Ditemukan {h3_null} baris dengan h3_res6 null."
            )

        # Agregasi kategori per sel H3 res6
        res6 = (
            df.groupBy("h3_res6", "kategori_umkm")
            .agg(
                F.count("*").alias("jumlah_usaha")
            )
        )

        # Total usaha setiap sel H3 res6
        total_res6 = (
            df.groupBy("h3_res6")
            .agg(
                F.count("*").alias("total_usaha")
            )
        )

        total_sumber = df.count()
        total_agregat = (
            res6.agg(F.sum("jumlah_usaha")).first()[0]
        )

        jumlah_sel = total_res6.count()
        jumlah_baris = res6.count()

        duplikat = (
            res6.groupBy("h3_res6", "kategori_umkm")
            .count()
            .filter(F.col("count") > 1)
            .count()
        )

        print("\n========== VALIDASI H3 RES6 ==========")
        print("Total sumber             :", f"{total_sumber:,}")
        print("Total agregat kategori   :", f"{total_agregat:,}")
        print("Jumlah sel res6          :", f"{jumlah_sel:,}")
        print("Jumlah baris agregat     :", f"{jumlah_baris:,}")
        print("H3 null                  :", h3_null)
        print("Duplikat sel-kategori    :", duplikat)

        if total_sumber != total_agregat:
            raise ValueError(
                "Jumlah agregat tidak sesuai dengan sumber!"
            )

        if duplikat:
            raise ValueError(
                "Ditemukan duplikasi kombinasi sel dan kategori!"
            )

        print("\n========== DISTRIBUSI USAHA PER SEL ==========")
        total_res6.orderBy(
            F.desc("total_usaha")
        ).show(20, truncate=False)

        print("\n========== DISTRIBUSI KATEGORI ==========")
        res6.orderBy(
            "h3_res6",
            F.desc("jumlah_usaha")
        ).show(100, truncate=False)

        print("\n[WRITE] Menyimpan agregasi H3 res6 Full...")
        res6.write.mode("errorifexists").parquet(
            str(output_path)
        )

        print("\n========== BUILD SELESAI ==========")
        print("Output :", output_path)
        print("Durasi :", f"{time.perf_counter() - mulai:.2f} detik")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
