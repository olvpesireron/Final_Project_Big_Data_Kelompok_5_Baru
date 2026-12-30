import argparse
import json
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
    MapType,
)
from shapely.geometry import shape


BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "data" / "landing" / "full"
OUTPUT_DIR = BASE_DIR / "data" / "bronze" / "full"

DATASETS = ["usaha", "bangunan", "jalan", "batas"]

SCHEMA_HASIL = StructType([
    StructField("osm_id", StringType(), True),
    StructField("nama", StringType(), True),
    StructField("tag", MapType(StringType(), StringType()), True),
    StructField("geometry_type", StringType(), True),
    StructField("lat", DoubleType(), True),
    StructField("lon", DoubleType(), True),
    StructField("geometry_wkt", StringType(), True),
])


@F.udf(SCHEMA_HASIL)
def parse_osm(feature_json):
    if feature_json is None:
        return None

    try:
        feature = json.loads(feature_json.lstrip("\x1e"))
        osm_id = str(feature.get("id", ""))

        properties = feature.get("properties") or {}
        tags = {
            str(k): str(v)
            for k, v in properties.items()
            if v is not None
        }

        nama = properties.get("name")
        geometry_data = feature.get("geometry")

        if not geometry_data:
            return None

        geom = shape(geometry_data)

        if geom.is_empty:
            return None

        titik = geom.centroid

        if titik.is_empty:
            return None

        return {
            "osm_id": osm_id,
            "nama": str(nama) if nama is not None else None,
            "tag": tags,
            "geometry_type": geom.geom_type,
            "lat": float(titik.y),
            "lon": float(titik.x),
            "geometry_wkt": geom.wkt,
        }

    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline Bronze OSM Full"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=DATASETS,
    )
    parser.add_argument(
        "--master",
        default=None,
        help="Master Spark; jika kosong, gunakan konfigurasi dari spark-submit",
    )
    parser.add_argument(
       "--output",
       default=None,
       help="Nama direktori output relatif terhadap data/bronze/full",
    )
    args = parser.parse_args()

    dataset = args.dataset
    input_file = INPUT_DIR / f"{dataset}.geojsonseq"

    output_name = args.output or f"osm_{dataset}"
    output_path = OUTPUT_DIR / output_name

    if Path(output_name).name != output_name:
       raise ValueError("--output hanya boleh berupa nama direktori, bukan path")

    if not input_file.is_file():
        raise FileNotFoundError(
            f"File input tidak ditemukan: {input_file}"
        )

    if output_path.exists():
        raise FileExistsError(
            f"Output sudah ada, tidak akan ditimpa: {output_path}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    builder = (
        SparkSession.builder
        .appName(f"Bronze OSM Full - {dataset}")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.files.maxPartitionBytes", str(64 * 1024 * 1024))
        .config("spark.hadoop.fs.permissions.umask-mode", "0002")
    )

    if args.master:
        builder = builder.master(args.master)

    spark = builder.getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    try:
        print("=" * 65)
        print(f"BRONZE OSM FULL: {dataset.upper()}")
        print(f"Master       : {spark.sparkContext.master}")
        print(f"Input        : {input_file}")
        print(f"Output       : {output_path}")
        print("=" * 65)

        raw = spark.read.text(str(input_file))

        hasil = (
            raw
            .withColumn("hasil", parse_osm(F.col("value")))
            .where(F.col("hasil").isNotNull())
            .select("hasil.*")
        )

        # Satu kali eksekusi parsing: langsung tulis ke Parquet.
        hasil.write.mode("errorifexists").parquet(str(output_path))

        # Validasi dilakukan dengan membaca hasil Parquet.
        tersimpan = spark.read.parquet(str(output_path))
        jumlah = tersimpan.count()

        print("\n===== HASIL BRONZE =====")
        print(f"Jumlah baris tersimpan: {jumlah:,}")

        print("\nDistribusi geometri:")
        tersimpan.groupBy("geometry_type").count().show()

        print("\nPemeriksaan NULL:")
        kolom = [
            "osm_id", "tag", "geometry_type",
            "lat", "lon", "geometry_wkt",
        ]
        tersimpan.select([
            F.sum(F.col(c).isNull().cast("long")).alias(c)
            for c in kolom
        ]).show()

        print("\nContoh data:")
        tersimpan.select(
            "osm_id", "nama", "geometry_type", "lat", "lon"
        ).show(5, truncate=False)

        print(f"\nBRONZE FULL {dataset.upper()} SELESAI.")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
