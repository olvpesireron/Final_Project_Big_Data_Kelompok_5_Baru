
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data/silver/silver_osm_usaha_h3"
OUTPUT = BASE_DIR / "data/silver/silver_h3_res6_usaha_agregat"

spark = (
    SparkSession.builder
    .appName("Agregasi H3 Resolusi 6")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

df = spark.read.parquet(str(INPUT))

# Agregasi langsung dari data usaha
res6 = (
    df.groupBy("h3_res6", "kategori_umkm")
    .agg(
        F.count("*").alias("jumlah_usaha")
    )
)

# Total usaha setiap sel res6
total_res6 = (
    df.groupBy("h3_res6")
    .agg(
        F.count("*").alias("total_usaha")
    )
)

print("===== AGREGASI H3 RESOLUSI 6 =====")

print("Jumlah sel res6:", total_res6.count())
print("Jumlah baris agregat kategori:", res6.count())

print("\nDistribusi usaha per sel:")
total_res6.orderBy(
    F.desc("total_usaha")
).show(20, truncate=False)

print("\nDistribusi kategori:")
res6.orderBy(
    "h3_res6",
    F.desc("jumlah_usaha")
).show(100, truncate=False)

# Validasi total
total_sumber = df.count()

total_agregat = (
    res6.agg(F.sum("jumlah_usaha")).first()[0]
)

print("\nTotal sumber:", total_sumber)
print("Total agregat:", total_agregat)

if total_sumber != total_agregat:
    raise ValueError("Jumlah agregat tidak sesuai!")

res6.write.mode("overwrite").parquet(str(OUTPUT))

print("\nOutput:", OUTPUT)
print("===== SELESAI =====")

spark.stop()
