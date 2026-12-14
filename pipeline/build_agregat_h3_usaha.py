
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, types as T
import h3

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data/silver/silver_osm_usaha_h3"

OUTPUT_AGREGAT = (
    BASE_DIR / "data/silver/silver_h3_usaha_agregat"
)

OUTPUT_INDEKS = (
    BASE_DIR / "data/silver/silver_indeks_h3_usaha"
)

spark = (
    SparkSession.builder
    .appName("Agregasi H3 UMKM")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .getOrCreate()
)

df = spark.read.parquet(str(INPUT))

# 1. Agregasi usaha berdasarkan H3 res8 dan kategori
agregat = (
    df.groupBy(
        "h3_res8",
        "h3_res6",
        "kategori_umkm"
    )
    .agg(
        F.count("*").alias("jumlah_usaha")
    )
)

# 2. Total usaha pada setiap sel H3 res8
total_sel = (
    df.groupBy("h3_res8", "h3_res6")
    .agg(
        F.count("*").alias("jumlah_usaha")
    )
)

# 3. Membuat koordinat pusat sel H3
@F.udf(T.DoubleType())
def center_lat(cell):
    if cell is None:
        return None
    return float(h3.cell_to_latlng(cell)[0])


@F.udf(T.DoubleType())
def center_lon(cell):
    if cell is None:
        return None
    return float(h3.cell_to_latlng(cell)[1])


indeks = (
    total_sel
    .withColumn("center_lat", center_lat("h3_res8"))
    .withColumn("center_lon", center_lon("h3_res8"))
)

# 4. Simpan kedua tabel
agregat.write.mode("overwrite").parquet(
    str(OUTPUT_AGREGAT)
)

indeks.write.mode("overwrite").parquet(
    str(OUTPUT_INDEKS)
)

# 5. Validasi jumlah
print("===== HASIL AGREGASI H3 =====")

print("Total record sumber:", df.count())
print("Total baris agregat kategori:", agregat.count())
print("Total sel H3 unik:", indeks.count())

print("\nDistribusi jumlah usaha per sel:")
indeks.orderBy(
    F.desc("jumlah_usaha")
).show(20, truncate=False)

print("\nDistribusi kategori:")
agregat.groupBy(
    "kategori_umkm"
).agg(
    F.sum("jumlah_usaha").alias("total_usaha")
).orderBy(
    F.desc("total_usaha")
).show(20, truncate=False)

print("\nValidasi total:")
print(
    "Total agregat:",
    indeks.agg(F.sum("jumlah_usaha")).first()[0]
)

print("\nOutput agregat:", OUTPUT_AGREGAT)
print("Output indeks:", OUTPUT_INDEKS)

print("===== SELESAI =====")

spark.stop()
