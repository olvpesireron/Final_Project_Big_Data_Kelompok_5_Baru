
from pathlib import Path
from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent

spark = (
    SparkSession.builder
    .appName("Audit Poligon Wilayah")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

df = spark.read.parquet(
    str(BASE_DIR / "data" / "bronze" / "osm_batas")
)

# Ambil hanya poligon administratif level 6, 7, dan 8
wilayah = (
    df.filter(
        (F.col("geometry_type") == "MultiPolygon") &
        (F.col("tag").getItem("boundary") == "administrative") &
        (F.col("tag").getItem("admin_level").isin("6", "7", "8"))
    )
    .select(
        "osm_id",
        F.col("tag").getItem("admin_level").alias("admin_level"),
        F.col("tag").getItem("name").alias("nama_tag"),
        F.col("tag").getItem("official_name").alias("nama_resmi"),
        F.col("tag").getItem("wikidata").alias("wikidata"),
        F.col("geometry_wkt")
    )
    .withColumn(
        "nama_wilayah",
        F.coalesce("nama_tag", "nama_resmi")
    )
)

print("===== RINGKASAN POLIGON ADMINISTRATIF =====")

wilayah.groupBy("admin_level").agg(
    F.count("*").alias("total_poligon"),
    F.sum(
        F.when(F.col("nama_wilayah").isNull(), 1).otherwise(0)
    ).alias("nama_kosong"),
    F.countDistinct("nama_wilayah").alias("nama_unik")
).orderBy("admin_level").show()

print("\n===== DAFTAR WILAYAH LEVEL 6 =====")

wilayah.filter(
    F.col("admin_level") == "6"
).select(
    "osm_id", "nama_wilayah", "wikidata"
).orderBy("nama_wilayah").show(100, truncate=False)

print("\n===== DAFTAR WILAYAH LEVEL 7 =====")

wilayah.filter(
    F.col("admin_level") == "7"
).select(
    "osm_id", "nama_wilayah", "wikidata"
).orderBy("nama_wilayah").show(200, truncate=False)

print("\n===== NAMA KOSONG =====")

wilayah.filter(
    F.col("nama_wilayah").isNull()
).select(
    "osm_id", "admin_level", "wikidata"
).show(50, truncate=False)

spark.stop()
