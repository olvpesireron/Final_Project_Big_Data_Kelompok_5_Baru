
from pathlib import Path
import json

from shapely.geometry import shape, Point
from shapely import wkb

from pyspark.sql import SparkSession, functions as F, types as T

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data/silver/silver_osm_usaha_h3"

BOUNDARY = BASE_DIR / "data/raw/kota_bandung_boundary_2d.geojson"

OUTPUT_DALAM = BASE_DIR / "data/silver/silver_osm_usaha_bandung"
OUTPUT_AUDIT = BASE_DIR / "data/audit/validasi_spasial_usaha"

# 1. Baca batas Kota Bandung
with open(BOUNDARY, "r", encoding="utf-8") as f:
    geojson = json.load(f)

if geojson["type"] == "FeatureCollection":
    features = geojson["features"]
    geometries = [shape(feature["geometry"]) for feature in features]
    from shapely.ops import unary_union
    boundary_geom = unary_union(geometries)
elif geojson["type"] == "Feature":
    boundary_geom = shape(geojson["geometry"])
else:
    boundary_geom = shape(geojson)

if boundary_geom.is_empty or not boundary_geom.is_valid:
    raise ValueError("Geometri batas Kota Bandung kosong atau tidak valid")

boundary_wkb = boundary_geom.wkb

# 2. Inisialisasi Spark
spark = (
    SparkSession.builder
    .appName("Validasi Spasial Usaha Bandung")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

# 3. Broadcast geometri batas
boundary_broadcast = spark.sparkContext.broadcast(boundary_wkb)

@F.udf(T.StringType())
def cek_dalam_bandung(lat, lon):
    if lat is None or lon is None:
        return "KOORDINAT_KOSONG"

    try:
        boundary = wkb.loads(boundary_broadcast.value)
        titik = Point(float(lon), float(lat))

        if boundary.covers(titik):
            return "DALAM_BANDUNG"

        return "LUAR_BANDUNG"

    except Exception:
        return "GEOMETRI_TIDAK_VALID"


# 4. Baca data usaha
df = spark.read.parquet(str(INPUT))

hasil = df.withColumn(
    "status_wilayah",
    cek_dalam_bandung(F.col("lat"), F.col("lon"))
)

# 5. Ringkasan validasi
print("===== VALIDASI SPASIAL USAHA =====")

hasil.groupBy("status_wilayah").count().show()

print("Total record:", hasil.count())

print("\n===== CONTOH USAHA DI LUAR BANDUNG =====")

hasil.filter(
    F.col("status_wilayah") != "DALAM_BANDUNG"
).select(
    "osm_id",
    "nama",
    "kategori_umkm",
    "lat",
    "lon",
    "status_wilayah"
).show(30, truncate=False)

# 6. Pisahkan data dalam dan di luar
dalam = hasil.filter(
    F.col("status_wilayah") == "DALAM_BANDUNG"
)

audit = hasil.filter(
    F.col("status_wilayah") != "DALAM_BANDUNG"
)

# 7. Simpan hasil
dalam.write.mode("overwrite").parquet(str(OUTPUT_DALAM))
audit.write.mode("overwrite").parquet(str(OUTPUT_AUDIT))

print("\nTotal usaha dalam Bandung:", dalam.count())
print("Total objek untuk audit:", audit.count())

print("\nOutput dalam Bandung:", OUTPUT_DALAM)
print("Output audit:", OUTPUT_AUDIT)

print("===== VALIDASI SELESAI =====")

spark.stop()
