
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


# ============================================================
# KONFIGURASI
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "data" / "landing" / "osm"
OUTPUT_DIR = BASE_DIR / "data" / "bronze"

DATASETS = ["usaha", "bangunan", "jalan", "batas"]


# ============================================================
# SPARK SESSION
# ============================================================

spark = (
    SparkSession.builder
    .appName("Bronze OSM Kota Bandung")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


# ============================================================
# SKEMA HASIL EKSTRAKSI
# ============================================================

schema_hasil = StructType([
    StructField("osm_id", StringType(), True),
    StructField("nama", StringType(), True),
    StructField("tag", MapType(StringType(), StringType()), True),
    StructField("geometry_type", StringType(), True),
    StructField("lat", DoubleType(), True),
    StructField("lon", DoubleType(), True),
    StructField("geometry_wkt", StringType(), True),
])


# ============================================================
# FUNGSI PARSING GEOJSON
# ============================================================

@F.udf(schema_hasil)
def parse_osm(feature_json):

    if feature_json is None:
        return None

    try:
        feature_json = feature_json.lstrip("\x1e")
        feature = json.loads(feature_json)

        osm_id = str(feature.get("id", ""))

        properties = feature.get("properties") or {}

        # Pertahankan seluruh tag OSM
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

        # Titik representatif untuk setiap geometri
        titik = geom.centroid

        if titik.is_empty:
            return None

        lon = float(titik.x)
        lat = float(titik.y)

        return {
            "osm_id": osm_id,
            "nama": str(nama) if nama is not None else None,
            "tag": tags,
            "geometry_type": geom.geom_type,
            "lat": lat,
            "lon": lon,
            "geometry_wkt": geom.wkt,
        }

    except Exception:
        return None


# ============================================================
# PROSES BRONZE UNTUK EMPAT DATASET OSM
# ============================================================

def proses_bronze(nama_dataset):

    input_file = INPUT_DIR / f"{nama_dataset}.geojsonseq"
    output_path = OUTPUT_DIR / f"osm_{nama_dataset}"

    print("\n" + "=" * 60)
    print(f"MEMPROSES DATASET: {nama_dataset.upper()}")
    print("=" * 60)

    if not input_file.exists():
        print(f"File tidak ditemukan: {input_file}")
        return

    # Baca setiap baris sebagai teks, bukan JSON Spark.
    # Ini menghindari masalah geometri dengan kedalaman koordinat berbeda.
    raw = spark.read.text(str(input_file))

    total_awal = raw.count()

    print(f"Jumlah objek awal: {total_awal}")

    hasil = (
        raw
        .withColumn("hasil", parse_osm(F.col("value")))
        .where(F.col("hasil").isNotNull())
        .select("hasil.*")
    )

    total_valid = hasil.count()

    print(f"Jumlah objek valid: {total_valid}")
    print(f"Jumlah objek gagal: {total_awal - total_valid}")

    # Simpan sebagai Parquet
    (
        hasil.write
        .mode("overwrite")
        .parquet(str(output_path))
    )

    print(f"Data tersimpan di: {output_path}")

    print("Contoh hasil:")
    hasil.select(
        "osm_id",
        "nama",
        "geometry_type",
        "lat",
        "lon"
    ).show(5, truncate=False)


# ============================================================
# MAIN PROGRAM
# ============================================================

if __name__ == "__main__":

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        for dataset in DATASETS:
            proses_bronze(dataset)

        print("\nSEMUA PROSES BRONZE OSM SELESAI.")

    finally:
        spark.stop()
