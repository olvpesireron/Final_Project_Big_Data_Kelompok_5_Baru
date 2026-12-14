
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
BRONZE_DIR = BASE_DIR / "data" / "bronze"

spark = (
    SparkSession.builder
    .appName("Validasi Bronze OSM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

datasets = ["usaha", "bangunan", "jalan", "batas"]

try:
    for dataset in datasets:
        path = BRONZE_DIR / f"osm_{dataset}"

        print("\n" + "=" * 60)
        print(f"VALIDASI BRONZE: {dataset.upper()}")
        print("=" * 60)

        if not path.exists():
            print("Folder tidak ditemukan!")
            continue

        df = spark.read.parquet(str(path))

        print("Jumlah baris:", df.count())

        print("\nSkema:")
        df.printSchema()

        print("\nDistribusi jenis geometri:")
        df.groupBy("geometry_type").count().show()

        print("\nPemeriksaan nilai NULL:")
        df.select([
            F.sum(F.col(c).isNull().cast("int")).alias(c)
            for c in [
                "osm_id",
                "tag",
                "geometry_type",
                "lat",
                "lon",
                "geometry_wkt",
            ]
        ]).show()

        print("\nContoh tag OSM:")
        df.select("osm_id", "nama", "tag").show(
            3, truncate=False
        )

finally:
    spark.stop()
