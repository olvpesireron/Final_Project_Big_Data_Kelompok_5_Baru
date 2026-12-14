
from pathlib import Path
from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT = BASE_DIR / "data" / "silver" / "silver_osm_usaha"

spark = (
    SparkSession.builder
    .appName("Cek Silver OSM Usaha")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

df = spark.read.parquet(str(INPUT))

print("===== VALIDASI SILVER OSM USAHA =====")
print("Total record:", df.count())

print("\nJumlah ID kosong:")
df.select(
    F.sum(F.col("osm_id").isNull().cast("int")).alias("osm_id_null"),
    F.sum(F.col("kategori_umkm").isNull().cast("int")).alias("kategori_null"),
    F.sum(F.col("geometry_wkt").isNull().cast("int")).alias("geometry_null"),
).show()

print("\nJumlah ID duplikat:")
df.groupBy("osm_id").count().filter(
    F.col("count") > 1
).show(20, truncate=False)

print("\nJumlah kategori:")
df.groupBy("kategori_umkm").count().orderBy(
    F.desc("count")
).show(20, truncate=False)

print("\nContoh record:")
df.select(
    "osm_id",
    "osm_id_way_sumber",
    "nama",
    "kategori_umkm",
    "geometry_type",
    "lat",
    "lon"
).show(10, truncate=False)

print("\n===== VALIDASI SELESAI =====")
spark.stop()
