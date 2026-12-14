
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
BRONZE_DIR = BASE_DIR / "data" / "bronze"

spark = (
    SparkSession.builder
    .appName("Audit Tag OSM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

datasets = ["usaha", "bangunan", "jalan", "batas"]

try:
    for dataset in datasets:

        path = BRONZE_DIR / f"osm_{dataset}"

        print("\n" + "=" * 65)
        print(f"AUDIT TAG: {dataset.upper()}")
        print("=" * 65)

        df = spark.read.parquet(str(path))

        print("\nDistribusi geometri:")
        df.groupBy("geometry_type").count().show()

        print("\nTag utama:")

        df.select(
            F.explode(F.map_entries("tag")).alias("entry")
        ).select(
            F.col("entry.key").alias("tag_key"),
            F.col("entry.value").alias("tag_value")
        ).groupBy("tag_key").count().orderBy(
            F.desc("count")
        ).show(20, truncate=False)

        print("\nContoh objek tanpa nama:")
        df.filter(
            F.col("nama").isNull()
        ).select(
            "osm_id",
            "geometry_type",
            "tag"
        ).show(5, truncate=False)

finally:
    spark.stop()
