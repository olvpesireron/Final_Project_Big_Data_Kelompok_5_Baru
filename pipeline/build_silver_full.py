#!/usr/bin/env python3
"""
Pipeline Bronze -> Silver untuk profil Full TitikRintis.

Sumber:
- Bronze OSM usaha
- Bronze OSM bangunan
- Bronze OSM jalan
- Bronze OSM batas administratif
- Audit hierarki administrasi Full

Output:
- silver_usaha_full
- silver_bangunan_full
- silver_jalan_full
- silver_batas_full
- silver_hierarki_admin_full
- silver_hierarki_admin_review
- silver_hierarki_admin_tidak_cocok

Catatan:
- Tidak menghapus pasangan duplikasi way-area pada Usaha Full
  karena audit pasangan duplikasi Full belum tersedia.
- Hierarki VALID dipisahkan dari PERLU_REVIEW dan TIDAK_COCOK.
- Output tidak ditimpa kecuali menggunakan --overwrite.
"""

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from mapping_usaha import OSM_MAPPING


ROOT = Path(__file__).resolve().parents[1]

SOURCE_RELATIVE = {
    "usaha": Path("bronze/full/osm_usaha_cluster_w4"),
    "bangunan": Path("bronze/full/osm_bangunan_cluster_w4"),
    "jalan": Path("bronze/full/osm_jalan_cluster_w4"),
    "batas": Path("bronze/full/osm_batas_cluster_w4_final"),
    "hierarki": Path("audit/full/hierarki_administrasi/hierarki_admin_full_parquet"),
}


def buat_daftar_sumber(data_root):
    return {
        nama: data_root / path
        for nama, path in SOURCE_RELATIVE.items()
    }


def parse_args():
    parser = argparse.ArgumentParser(
        description="Membangun Silver Full dari Bronze Full."
    )
    parser.add_argument(
        "--profile",
        choices=["full"],
        default="full",
        help="Profil data yang diproses.",
    )
    parser.add_argument(
        "--mode",
        choices=["local", "cluster"],
        default="local",
        help="Mode Spark. Mode cluster dijalankan melalui spark-submit.",
    )
    parser.add_argument(
        "--data-root",
        default=str(ROOT / "data"),
        help="Direktori root data yang berisi bronze/ dan audit/.",
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/silver/full"),
        help="Direktori output final Silver Full.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Bangun ulang output; output final lama disimpan sebagai backup.",
    )
    return parser.parse_args()


def buat_spark(mode):
    builder = (
        SparkSession.builder
        .appName("TitikRintis-Build-Silver-Full")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
        .config("spark.sql.shuffle.partitions", "16")
    )

    if mode == "local":
        builder = builder.master("local[*]")

    return builder.getOrCreate()


def validasi_sumber(sources):
    for nama, path in sources.items():
        if not path.exists():
            raise FileNotFoundError(
                f"Sumber {nama} tidak ditemukan: {path}"
            )

        if path.is_dir() and not any(path.glob("*.parquet")):
            raise FileNotFoundError(
                f"Tidak ditemukan file Parquet langsung di: {path}"
            )

        print(f"[OK] Sumber {nama}: {path}")


def validasi_id(df, nama):
    ringkasan = df.agg(
        F.count("*").alias("jumlah"),
        F.sum(
            F.when(
                F.col("osm_id").isNull()
                | (F.trim(F.col("osm_id")) == ""),
                1,
            ).otherwise(0)
        ).alias("id_kosong"),
    ).first()

    jumlah = ringkasan["jumlah"]
    id_null = ringkasan["id_kosong"] or 0

    if id_null:
        raise ValueError(
            f"{nama}: ditemukan {id_null} baris dengan osm_id kosong."
        )

    print(f"[VALID] {nama}: {jumlah:,} baris; osm_id kosong: {id_null}")
    return jumlah


def kategori_expression():
    amenity = F.element_at("tag", "amenity")
    shop = F.element_at("tag", "shop")
    craft = F.element_at("tag", "craft")

    hasil = None

    # Urutan mengikuti prioritas mapping bersama.
    for pasangan, kategori in OSM_MAPPING.items():
        key, value = pasangan.split("=", 1)

        if key == "amenity":
            kondisi = amenity == value
        elif key == "shop":
            kondisi = shop == value
        elif key == "craft":
            kondisi = craft == value
        else:
            continue

        if hasil is None:
            hasil = F.when(kondisi, kategori)
        else:
            hasil = hasil.when(kondisi, kategori)

    return hasil.otherwise(F.lit(None).cast("string"))


def tulis_parquet(df, tujuan, nama, overwrite):
    if tujuan.exists():
        if not overwrite:
            raise FileExistsError(
                f"Output sudah ada: {tujuan}\n"
                "Gunakan --overwrite jika memang ingin menggantinya."
            )
        shutil.rmtree(tujuan)

    print(f"[WRITE] {nama} -> {tujuan}")
    df.write.mode("errorifexists").parquet(str(tujuan))
    print(f"[OK] Selesai menulis {nama}")


def main():
    args = parse_args()
    mulai = time.perf_counter()

    data_root = Path(args.data_root).expanduser().resolve()
    final_output_root = Path(args.output_root).expanduser().resolve()
    sources = buat_daftar_sumber(data_root)

    print("=" * 72)
    print("TITIKRINTIS - BUILD SILVER FULL")
    print("=" * 72)
    print("Profile     :", args.profile)
    print("Mode        :", args.mode)
    print("Data root   :", data_root)
    print("Output final:", final_output_root)

    validasi_sumber(sources)

    output_names = [
        "silver_usaha_full",
        "silver_bangunan_full",
        "silver_jalan_full",
        "silver_batas_full",
        "silver_hierarki_admin_full",
        "silver_hierarki_admin_review",
        "silver_hierarki_admin_tidak_cocok",
    ]

    if final_output_root.exists() and any(final_output_root.iterdir()):
        if not args.overwrite:
            raise FileExistsError(
                f"Direktori output final tidak kosong: {final_output_root}. "
                "Gunakan --overwrite untuk menggantinya. "
                "Output lama akan disimpan sebagai backup."
            )

    final_output_root.parent.mkdir(parents=True, exist_ok=True)
    staging_root = final_output_root.parent / (
        f".{final_output_root.name}.staging-{os.getpid()}"
    )

    if staging_root.exists():
        raise FileExistsError(
            f"Direktori staging sudah ada: {staging_root}. "
            "Periksa dahulu sebelum melanjutkan."
        )

    staging_root.mkdir(parents=True)
    output_root = staging_root

    print("Staging     :", staging_root)

    spark = buat_spark(args.mode)

    try:
        # ------------------------------------------------------------
        # 1. USAHA
        # ------------------------------------------------------------
        print("\n========== SILVER USAHA FULL ==========")

        usaha_bronze = spark.read.parquet(
            str(sources["usaha"])
        )

        usaha = (
            usaha_bronze
            .withColumn("kategori_umkm", kategori_expression())
            .filter(F.col("kategori_umkm").isNotNull())
            .withColumn(
                "status_deduplikasi",
                F.lit("belum_diaudit_full")
            )
            .select(
                "osm_id",
                "nama",
                "kategori_umkm",
                "tag",
                "geometry_type",
                "lat",
                "lon",
                "geometry_wkt",
                "status_deduplikasi",
            )
        )

        jumlah_usaha = validasi_id(usaha, "Usaha Full")
        usaha.groupBy("kategori_umkm").count().orderBy(
            F.desc("count")
        ).show(20, truncate=False)

        tulis_parquet(
            usaha,
            output_root / "silver_usaha_full",
            "Silver Usaha Full",
            args.overwrite,
        )

        # ------------------------------------------------------------
        # 2. BANGUNAN
        # ------------------------------------------------------------
        print("\n========== SILVER BANGUNAN FULL ==========")

        bangunan_bronze = spark.read.parquet(
            str(sources["bangunan"])
        )

        bangunan = (
            bangunan_bronze
            .withColumn(
                "jenis_bangunan",
                F.element_at("tag", "building")
            )
            .filter(F.col("jenis_bangunan").isNotNull())
            .select(
                "osm_id",
                "nama",
                "jenis_bangunan",
                "tag",
                "geometry_type",
                "lat",
                "lon",
                "geometry_wkt",
            )
        )

        jumlah_bangunan = validasi_id(bangunan, "Bangunan Full")

        tulis_parquet(
            bangunan,
            output_root / "silver_bangunan_full",
            "Silver Bangunan Full",
            args.overwrite,
        )

        # ------------------------------------------------------------
        # 3. JALAN
        # ------------------------------------------------------------
        print("\n========== SILVER JALAN FULL ==========")

        jalan_bronze = spark.read.parquet(
            str(sources["jalan"])
        )

        jalan = (
            jalan_bronze
            .withColumn(
                "jenis_jalan",
                F.element_at("tag", "highway")
            )
            .filter(F.col("jenis_jalan").isNotNull())
            .select(
                "osm_id",
                "nama",
                "jenis_jalan",
                "tag",
                "geometry_type",
                "lat",
                "lon",
                "geometry_wkt",
            )
        )

        jumlah_jalan = validasi_id(jalan, "Jalan Full")

        tulis_parquet(
            jalan,
            output_root / "silver_jalan_full",
            "Silver Jalan Full",
            args.overwrite,
        )

        # ------------------------------------------------------------
        # 4. BATAS ADMINISTRATIF
        # ------------------------------------------------------------
        print("\n========== SILVER BATAS FULL ==========")

        batas_bronze = spark.read.parquet(
            str(sources["batas"])
        )

        batas = (
            batas_bronze
            .withColumn(
                "jenis_batas",
                F.element_at("tag", "boundary")
            )
            .withColumn(
                "admin_level",
                F.element_at("tag", "admin_level")
            )
            .filter(F.col("jenis_batas") == "administrative")
            .select(
                "osm_id",
                "nama",
                "admin_level",
                "jenis_batas",
                "tag",
                "geometry_type",
                "lat",
                "lon",
                "geometry_wkt",
            )
        )

        jumlah_batas = validasi_id(batas, "Batas Administratif Full")

        batas.groupBy("admin_level", "geometry_type").count().orderBy(
            "admin_level", "geometry_type"
        ).show(50, truncate=False)

        tulis_parquet(
            batas,
            output_root / "silver_batas_full",
            "Silver Batas Full",
            args.overwrite,
        )

        # ------------------------------------------------------------
        # 5. HIERARKI ADMINISTRASI
        # ------------------------------------------------------------
        print("\n========== SILVER HIERARKI ADMIN FULL ==========")

        hierarki_bronze = spark.read.parquet(
            str(sources["hierarki"])
        )

        status_diizinkan = [
            "VALID",
            "PERLU_REVIEW",
            "TIDAK_COCOK",
        ]

        status_aktual = {
            row["status_validasi"]
            for row in hierarki_bronze.select(
                "status_validasi"
            ).distinct().collect()
        }

        status_tidak_dikenal = status_aktual - set(status_diizinkan)
        if status_tidak_dikenal:
            raise ValueError(
                f"Status hierarki tidak dikenal: {status_tidak_dikenal}"
            )

        hierarki_bronze.groupBy("status_validasi").count().show(
            truncate=False
        )

        hierarki_valid = hierarki_bronze.filter(
            F.col("status_validasi") == "VALID"
        )

        hierarki_review = hierarki_bronze.filter(
            F.col("status_validasi") == "PERLU_REVIEW"
        )

        hierarki_tidak_cocok = hierarki_bronze.filter(
            F.col("status_validasi") == "TIDAK_COCOK"
        )

        jumlah_valid = hierarki_valid.count()
        jumlah_review = hierarki_review.count()
        jumlah_tidak_cocok = hierarki_tidak_cocok.count()
        jumlah_hierarki = hierarki_bronze.count()

        if jumlah_valid + jumlah_review + jumlah_tidak_cocok != jumlah_hierarki:
            raise ValueError(
                "Jumlah hasil pemisahan hierarki tidak sama dengan sumber."
            )

        print("VALID       :", f"{jumlah_valid:,}")
        print("PERLU_REVIEW:", f"{jumlah_review:,}")
        print("TIDAK_COCOK :", f"{jumlah_tidak_cocok:,}")

        tulis_parquet(
            hierarki_valid,
            output_root / "silver_hierarki_admin_full",
            "Hierarki Admin VALID",
            args.overwrite,
        )

        tulis_parquet(
            hierarki_review,
            output_root / "silver_hierarki_admin_review",
            "Hierarki Admin PERLU_REVIEW",
            args.overwrite,
        )

        tulis_parquet(
            hierarki_tidak_cocok,
            output_root / "silver_hierarki_admin_tidak_cocok",
            "Hierarki Admin TIDAK_COCOK",
            args.overwrite,
        )

        # ------------------------------------------------------------
        # PROMOSI STAGING MENJADI OUTPUT FINAL
        # ------------------------------------------------------------
        backup_root = None

        if final_output_root.exists():
            if any(final_output_root.iterdir()):
                if not args.overwrite:
                    raise FileExistsError(
                        f"Output final berubah selama proses: {final_output_root}"
                    )

                timestamp = time.strftime("%Y%m%d_%H%M%S")
                backup_root = final_output_root.parent / (
                    f"{final_output_root.name}.backup-{timestamp}-{os.getpid()}"
                )
                final_output_root.rename(backup_root)
                print("[BACKUP] Output lama disimpan di:", backup_root)
            else:
                final_output_root.rmdir()

        try:
            staging_root.rename(final_output_root)
        except Exception:
            if backup_root and backup_root.exists() and not final_output_root.exists():
                backup_root.rename(final_output_root)
            raise

        print("[PROMOTE] Staging berhasil menjadi:", final_output_root)

        # ------------------------------------------------------------
        # RINGKASAN
        # ------------------------------------------------------------
        durasi = time.perf_counter() - mulai

        print("\n" + "=" * 72)
        print("RINGKASAN BUILD SILVER FULL")
        print("=" * 72)
        print(f"Usaha                 : {jumlah_usaha:,}")
        print(f"Bangunan              : {jumlah_bangunan:,}")
        print(f"Jalan                 : {jumlah_jalan:,}")
        print(f"Batas administratif   : {jumlah_batas:,}")
        print(f"Hierarki VALID        : {jumlah_valid:,}")
        print(f"Hierarki PERLU_REVIEW : {jumlah_review:,}")
        print(f"Hierarki TIDAK_COCOK  : {jumlah_tidak_cocok:,}")
        print(f"Durasi                : {durasi:.2f} detik")
        print("Status                : BERHASIL")
        print("=" * 72)

    finally:
        spark.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\n[ERROR] Pipeline Silver Full gagal.")
        print(f"[ERROR] {type(exc).__name__}: {exc}")
        sys.exit(1)
