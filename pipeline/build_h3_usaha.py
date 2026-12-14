
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, types as T
import h3

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data" / "silver" / "silver_osm_usaha"
OUTPUT = BASE_DIR / "data" / "silver" / "silver_osm_usaha_h3"

spark = (
    SparkSession.builder
    .appName("Build H3 OSM Usaha")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

df = spark.read.parquet(str(INPUT))

@F.udf(T.StringType())
def buat_h3_res8(lat, lon):
    if lat is None or lon is None:
        return None

    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None

    return h3.latlng_to_cell(float(lat), float(lon), 8)


@F.udf(T.StringType())
def buat_h3_res6(cell):
    if cell is None:
        return None

    return h3.cell_to_parent(cell, 6)


hasil = (
    df.withColumn(
        "h3_res8",
        buat_h3_res8(F.col("lat"), F.col("lon"))
    )
    .withColumn(
        "h3_res6",
        buat_h3_res6(F.col("h3_res8"))
    )
)

print("===== VALIDASI H3 USAHA =====")

print("Total record:", hasil.count())

hasil.select(
    F.sum(F.col("h3_res8").isNull().cast("int")).alias("h3_res8_null"),
    F.sum(F.col("h3_res6").isNull().cast("int")).alias("h3_res6_null")
).show()

print("\nJumlah sel H3 unik:")
print("Resolusi 8:", hasil.select("h3_res8").distinct().count())
print("Resolusi 6:", hasil.select("h3_res6").distinct().count())

print("\nDistribusi H3 resolusi 6:")
hasil.groupBy("h3_res6").count().orderBy(
    F.desc("count")
).show(20, truncate=False)

print("\nContoh hasil:")
hasil.select(
    "osm_id",
    "nama",
    "kategori_umkm",
    "h3_res8",
    "h3_res6"
).show(10, truncate=False)

hasil.write.mode("overwrite").parquet(str(OUTPUT))

print("\nOutput:", OUTPUT)
print("===== BUILD H3 SELESAI =====")

spark.stop()
