
from itertools import count
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT = BASE_DIR / "data" / "bronze" / "osm_usaha"

spark = (
    SparkSession.builder
    .appName("Audit Kategori Usaha OSM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    df = spark.read.parquet(str(INPUT))

    # Ambil tag penting
    hasil = df.select(
        "osm_id",
        "nama",
        "geometry_type",
        F.element_at("tag", "amenity").alias("amenity"),
        F.element_at("tag", "shop").alias("shop"),
        F.element_at("tag", "craft").alias("craft"),
        F.element_at("tag", "office").alias("office"),
        F.element_at("tag", "tourism").alias("tourism"),
        F.element_at("tag", "leisure").alias("leisure"),
    )

    print("\nDISTRIBUSI TAG AMENITY")
    hasil.groupBy("amenity").count().orderBy(
        F.desc("count")
    ).show(40, truncate=False)

    print("\nDISTRIBUSI TAG SHOP")
    hasil.groupBy("shop").count().orderBy(
        F.desc("count")
    ).show(40, truncate=False)

    print("\nDISTRIBUSI TAG CRAFT")
    hasil.groupBy("craft").count().orderBy(
        F.desc("count")
    ).show(30, truncate=False)

    print("\nDISTRIBUSI TAG OFFICE")
    hasil.groupBy("office").count().orderBy(
        F.desc("count")
    ).show(30, truncate=False)

    print("\nJUMLAH OBJEK DENGAN TAG USAHA")
    hasil.filter(
        F.col("shop").isNotNull()
        | F.col("amenity").isNotNull()
        | F.col("craft").isNotNull()
        | F.col("office").isNotNull()
    ).count()
    print("Jumlah objek dengan tag usaha:", count)

    print("\nCONTOH OBJEK DENGAN TAG USAHA")
    hasil.filter(
        F.col("shop").isNotNull()
        | F.col("amenity").isNotNull()
        | F.col("craft").isNotNull()
        | F.col("office").isNotNull()
    ).select(
        "osm_id",
        "nama",
        "amenity",
        "shop",
        "craft",
        "office"
    ).show(30, truncate=False)

finally:
    spark.stop()
