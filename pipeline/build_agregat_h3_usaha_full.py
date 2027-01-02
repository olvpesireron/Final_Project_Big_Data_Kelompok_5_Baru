import argparse
import time
from pathlib import Path

import h3
from pyspark.sql import SparkSession, functions as F, types as T


ROOT = Path(__file__).resolve().parent.parent


def parse_args():
    parser = argparse.ArgumentParser(
        description="Agregasi H3 usaha Full."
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
        "--output-agregat",
        default=str(ROOT / "data/silver/full/silver_h3_usaha_agregat_full"),
    )

    parser.add_argument(
        "--output-indeks",
        default=str(ROOT / "data/silver/full/silver_indeks_h3_usaha_full"),
    )

    return parser.parse_args()


def buat_spark(mode):
    builder = (
        SparkSession.builder
        .appName("TitikRintis-Agregasi-H3-Usaha-Full")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.shuffle.partitions", "8")
    )

    if mode == "local":
        builder = builder.master("local[*]")

    return builder.getOrCreate()


@F.udf(T.DoubleType())
def center_lat(cell):
    if cell is None:
        return None
    return float(h3.cell_to_latlng(cell)[0])


@F.udf(T.DoubleType())
def center_lon(cell):
    if cell is None:
        return None
    return float(h3.cell_to_latlng(cell)[1])


def main():
    args = parse_args()
    mulai = time.perf_counter()

    input_path = Path(args.input).expanduser().resolve()
    output_agregat = Path(args.output_agregat).expanduser().resolve()
    output_indeks = Path(args.output_indeks).expanduser().resolve()

    print("=" * 72)
    print("TITIKRINTIS - AGREGASI H3 USAHA FULL")
    print("=" * 72)
    print("Mode           :", args.mode)
    print("Input          :", input_path)
    print("Output agregat :", output_agregat)
    print("Output indeks  :", output_indeks)

    if not input_path.is_dir():
        raise FileNotFoundError(
            f"Input H3 usaha tidak ditemukan: {input_path}"
        )

    for output in [output_agregat, output_indeks]:
        if output.exists():
            raise FileExistsError(
                f"Output sudah ada: {output}. "
                "Pindahkan atau audit output terlebih dahulu."
            )

    spark = buat_spark(args.mode)
    spark.sparkContext.setLogLevel("WARN")

    try:
        df = spark.read.parquet(str(input_path))

        kolom_wajib = {
            "osm_id",
            "h3_res8",
            "h3_res6",
            "kategori_umkm",
        }

        kolom_hilang = kolom_wajib - set(df.columns)
        if kolom_hilang:
            raise ValueError(
                f"Kolom wajib tidak ditemukan: {sorted(kolom_hilang)}"
            )

        jumlah_sumber = df.count()

        jumlah_h3_null = df.filter(
            F.col("h3_res8").isNull()
            | F.col("h3_res6").isNull()
        ).count()

        if jumlah_h3_null:
            raise ValueError(
                f"Ditemukan {jumlah_h3_null} baris dengan H3 null."
            )

        # 1. Agregasi usaha berdasarkan sel dan kategori.
        agregat = (
            df.groupBy(
                "h3_res8",
                "h3_res6",
                "kategori_umkm",
            )
            .agg(
                F.count("*").alias("jumlah_usaha")
            )
        )

        # 2. Total usaha per sel H3 res8.
        total_sel = (
            df.groupBy("h3_res8", "h3_res6")
            .agg(
                F.count("*").alias("jumlah_usaha")
            )
        )

        # 3. Koordinat pusat sel H3.
        indeks = (
            total_sel
            .withColumn("center_lat", center_lat("h3_res8"))
            .withColumn("center_lon", center_lon("h3_res8"))
        )

        # 4. Validasi agregasi kategori.
        total_agregat = (
            agregat
            .agg(F.sum("jumlah_usaha"))
            .first()[0]
        )

        total_indeks = (
            indeks
            .agg(F.sum("jumlah_usaha"))
            .first()[0]
        )

        jumlah_sel = indeks.count()
        jumlah_kategori = agregat.count()

        duplikat_indeks = (
            indeks
            .groupBy("h3_res8")
            .count()
            .filter(F.col("count") > 1)
            .count()
        )

        duplikat_kategori = (
            agregat
            .groupBy("h3_res8", "kategori_umkm")
            .count()
            .filter(F.col("count") > 1)
            .count()
        )

        koordinat_null = indeks.filter(
            F.col("center_lat").isNull()
            | F.col("center_lon").isNull()
        ).count()

        print("\n========== VALIDASI AGREGASI ==========")
        print("Total sumber          :", f"{jumlah_sumber:,}")
        print("Total agregat kategori:", f"{total_agregat:,}")
        print("Total indeks          :", f"{total_indeks:,}")
        print("Jumlah sel res8       :", f"{jumlah_sel:,}")
        print("Baris agregat kategori:", f"{jumlah_kategori:,}")
        print("Duplikat indeks       :", duplikat_indeks)
        print("Duplikat kategori     :", duplikat_kategori)
        print("Koordinat null        :", koordinat_null)

        if not (
            jumlah_sumber == total_agregat == total_indeks
        ):
            raise ValueError(
                "Total sumber, agregat, dan indeks tidak sama."
            )

        if duplikat_indeks or duplikat_kategori or koordinat_null:
            raise ValueError(
                "Validasi keunikan atau koordinat gagal."
            )

        print("\n========== DISTRIBUSI KATEGORI ==========")
        agregat.groupBy("kategori_umkm").agg(
            F.sum("jumlah_usaha").alias("total_usaha")
        ).orderBy(
            F.desc("total_usaha")
        ).show(20, truncate=False)

        print("\n========== CONTOH INDEKS H3 ==========")
        indeks.orderBy(
            F.desc("jumlah_usaha")
        ).show(10, truncate=False)

        # 5. Simpan kedua output.
        print("\n[WRITE] Agregat H3 usaha...")
        agregat.write.mode("errorifexists").parquet(
            str(output_agregat)
        )

        print("[WRITE] Indeks H3 usaha...")
        indeks.write.mode("errorifexists").parquet(
            str(output_indeks)
        )

        print("\n========== BUILD SELESAI ==========")
        print("Output agregat:", output_agregat)
        print("Output indeks :", output_indeks)
        print("Durasi        :", f"{time.perf_counter() - mulai:.2f} detik")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
