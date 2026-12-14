
from pathlib import Path
from pyspark.sql import SparkSession, functions as F
import h3

BASE_DIR = Path(__file__).resolve().parent.parent

spark = (
    SparkSession.builder
    .appName("Audit Batas Administrasi H3")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

print("===== VERSI H3 =====")
print(h3.__version__)

df = spark.read.parquet(
    str(BASE_DIR / "data" / "bronze" / "osm_batas")
)

print("\n===== JUMLAH GEOMETRI =====")
df.groupBy("geometry_type").count().show()

print("\n===== ADMIN LEVEL =====")
df.select(
    F.col("tag").getItem("admin_level").alias("admin_level"),
    F.col("tag").getItem("boundary").alias("boundary"),
    F.col("tag").getItem("name").alias("nama"),
    F.col("tag").getItem("official_name").alias("nama_resmi"),
    "geometry_type"
).groupBy(
    "admin_level", "boundary", "geometry_type"
).count().orderBy(
    "admin_level", F.desc("count")
).show(100, truncate=False)

print("\n===== CONTOH BATAS ADMINISTRASI =====")
df.filter(
    F.col("tag").getItem("boundary") == "administrative"
).select(
    "osm_id",
    "nama",
    "geometry_type",
    F.col("tag").getItem("admin_level").alias("admin_level"),
    "geometry_wkt"
).show(10, truncate=80)

spark.stop()
