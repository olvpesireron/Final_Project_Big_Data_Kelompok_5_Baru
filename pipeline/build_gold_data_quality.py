import os
from datetime import datetime, timezone

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)

# ==================================================
# 1. KONFIGURASI
# ==================================================

BASE = os.path.expanduser(
    "~/Final_Project_Big_Data_Kelompok_5_Baru"
)

INPUT = (
    f"{BASE}/data/silver/"
    "silver_osm_usaha_bandung_geometri_lolos"
)

OUTPUT = f"{BASE}/data/gold/gold_data_quality"

spark = (
    SparkSession.builder
    .appName("Build Gold Data Quality")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


# ==================================================
# 2. BACA DATA SILVER
# ==================================================

df = spark.read.parquet(INPUT)

total = df.count()
columns = set(df.columns)

print("===== DATA YANG DIPERIKSA =====")
print("Input:", INPUT)
print("Total record:", total)
print("Kolom:", sorted(columns))


# ==================================================
# 3. FUNGSI PEMBUAT CHECK
# ==================================================

results = []

def add_check(
    check_name,
    actual_value,
    expected_value,
    status,
    description
):
    results.append((
        "silver_osm_usaha_bandung",
        check_name,
        int(actual_value),
        str(expected_value),
        status,
        description
    ))


# ==================================================
# 4. PEMERIKSAAN STRUKTUR
# ==================================================

required_columns = [
    "osm_id",
    "kategori_umkm",
    "lat",
    "lon",
    "geometry_wkt",
    "h3_res8",
    "h3_res6"
]

missing_columns = [
    col for col in required_columns
    if col not in columns
]

add_check(
    "kolom_wajib_tersedia",
    len(required_columns) - len(missing_columns),
    f"{len(required_columns)} kolom wajib",
    "PASS" if not missing_columns else "FAIL",
    (
        "Semua kolom wajib tersedia."
        if not missing_columns
        else "Kolom hilang: " + ", ".join(missing_columns)
    )
)


# ==================================================
# 5. PEMERIKSAAN NULL
# ==================================================

for col in [
    "osm_id",
    "kategori_umkm",
    "lat",
    "lon",
    "geometry_wkt",
    "h3_res8",
    "h3_res6"
]:
    if col not in columns:
        continue

    null_count = df.filter(
        F.col(col).isNull()
    ).count()

    add_check(
        f"null_{col}",
        null_count,
        "0",
        "PASS" if null_count == 0 else "FAIL",
        f"Jumlah nilai kosong pada kolom {col}."
    )


# ==================================================
# 6. PEMERIKSAAN DUPLIKAT ID
# ==================================================

if "osm_id" in columns:
    distinct_id = df.select("osm_id").distinct().count()
    duplicate_id = total - distinct_id

    add_check(
        "duplikat_osm_id",
        duplicate_id,
        "0",
        "PASS" if duplicate_id == 0 else "FAIL",
        "Jumlah record dengan ID OSM yang berulang."
    )


# ==================================================
# 7. PEMERIKSAAN KOORDINAT
# ==================================================

if {"lat", "lon"}.issubset(columns):
    invalid_coordinates = df.filter(
        F.col("lat").isNull()
        | F.col("lon").isNull()
        | (F.col("lat") < -90)
        | (F.col("lat") > 90)
        | (F.col("lon") < -180)
        | (F.col("lon") > 180)
    ).count()

    add_check(
        "koordinat_tidak_valid",
        invalid_coordinates,
        "0",
        "PASS" if invalid_coordinates == 0 else "FAIL",
        "Koordinat kosong atau di luar rentang geografis."
    )


# ==================================================
# 8. PEMERIKSAAN GEOMETRI
# ==================================================

if "geometry_wkt" in columns:
    from shapely import wkt

    from pyspark.sql.types import BooleanType

    @F.udf(BooleanType())
    def cek_wkt_valid(value):
        if value is None:
            return False

        try:
            geom = wkt.loads(value)
            return not geom.is_empty and geom.is_valid
        except Exception:
            return False

    invalid_geometry = df.filter(
        ~cek_wkt_valid(F.col("geometry_wkt"))
    ).count()

    add_check(
        "geometri_tidak_valid",
        invalid_geometry,
        "0",
        "PASS" if invalid_geometry == 0 else "FAIL",
        "Geometri kosong, tidak valid, atau gagal dibaca."
    )

# ==================================================
# 9.A PEMERIKSAAN KATEGORI UMKM
# ==================================================

KATEGORI_VALID = [
    "Warung makan",
    "Kedai kopi",
    "Toko kelontong",
    "Laundry",
    "Bengkel motor",
    "Konter pulsa dan aksesori HP",
    "Fotokopi dan percetakan",
    "Pangkas rambut",
    "Toko roti dan kue",
    "Katering",
    "Toko bangunan",
    "Toko pakaian"
]

if "kategori_umkm" in columns:
    invalid_category = df.filter(
        F.col("kategori_umkm").isNull()
        | (~F.col("kategori_umkm").isin(KATEGORI_VALID))
    ).count()

    add_check(
        "kategori_umkm_tidak_valid",
        invalid_category,
        "0",
        "PASS" if invalid_category == 0 else "FAIL",
        "Kategori harus termasuk dalam 12 kategori UMKM yang disepakati."
    )

    print("\n===== DISTRIBUSI KATEGORI =====")
    df.groupBy("kategori_umkm") \
        .count() \
        .orderBy(F.desc("count")) \
        .show(20, truncate=False)


# ==================================================
# 9.B PEMERIKSAAN KONSISTENSI H3
# ==================================================

import h3

from pyspark.sql.types import BooleanType


# Validasi H3 res8 terhadap koordinat
def validasi_h3_res8(lat, lon, cell):
    if lat is None or lon is None or cell is None:
        return False

    try:
        if not h3.is_valid_cell(cell):
            return False

        if h3.get_resolution(cell) != 8:
            return False

        expected_cell = h3.latlng_to_cell(
            float(lat),
            float(lon),
            8
        )

        return cell == expected_cell

    except Exception:
        return False


# Validasi H3 res6 sebagai parent dari H3 res8
def validasi_h3_res6(cell8, cell6):
    if cell8 is None or cell6 is None:
        return False

    try:
        if not h3.is_valid_cell(cell8):
            return False

        if not h3.is_valid_cell(cell6):
            return False

        if h3.get_resolution(cell8) != 8:
            return False

        if h3.get_resolution(cell6) != 6:
            return False

        expected_parent = h3.cell_to_parent(
            cell8,
            6
        )

        return cell6 == expected_parent

    except Exception:
        return False


cek_h3_res8_udf = F.udf(
    validasi_h3_res8,
    BooleanType()
)

cek_h3_res6_udf = F.udf(
    validasi_h3_res6,
    BooleanType()
)


# Pemeriksaan jumlah sel unik
for col in ["h3_res8", "h3_res6"]:
    if col not in columns:
        continue

    distinct_cells = df.select(col).distinct().count()

    add_check(
        f"jumlah_sel_unik_{col}",
        distinct_cells,
        "Lebih dari 0 jika data tersedia",
        "PASS" if distinct_cells > 0 or total == 0 else "FAIL",
        f"Jumlah sel H3 unik pada {col}."
    )

# Pemeriksaan kesesuaian res8 dengan koordinat
if {"lat", "lon", "h3_res8"}.issubset(columns):

    invalid_h3_res8 = df.filter(
        ~cek_h3_res8_udf(
            F.col("lat"),
            F.col("lon"),
            F.col("h3_res8")
        )
    ).count()

    add_check(
        "h3_res8_tidak_valid_atau_tidak_sesuai_koordinat",
        invalid_h3_res8,
        "0",
        "PASS" if invalid_h3_res8 == 0 else "FAIL",
        "H3 res8 harus valid dan sesuai hasil perhitungan dari lat dan lon."
    )

# Pemeriksaan parent res6 dari res8
if {"h3_res8", "h3_res6"}.issubset(columns):

    invalid_h3_res6 = df.filter(
        ~cek_h3_res6_udf(
            F.col("h3_res8"),
            F.col("h3_res6")
        )
    ).count()

    add_check(
        "h3_res6_tidak_valid_atau_bukan_parent_res8",
        invalid_h3_res6,
        "0",
        "PASS" if invalid_h3_res6 == 0 else "FAIL",
        "H3 res6 harus valid dan merupakan parent dari H3 res8."
    )

# ==================================================
# 10. PEMERIKSAAN NAMA
# ==================================================

if "nama" in columns:
    unnamed = df.filter(
        F.col("nama").isNull()
        | (F.trim(F.col("nama")) == "")
    ).count()

    add_check(
        "nama_kosong",
        unnamed,
        "Dicatat sebagai informasi",
        "INFO",
        "Objek OSM tanpa nama tidak otomatis dianggap tidak valid."
    )


# ==================================================
# 11. KONSISTENSI TOTAL DATA
# ==================================================

add_check(
    "total_record_silver",
    total,
    "3127 berdasarkan hasil validasi geometri",
    "PASS" if total == 3127 else "REVIEW",
    "Perbandingan dengan hasil validasi geometri sebelumnya."
)


# ==================================================
# 12. SIMPAN GOLD DATA QUALITY
# ==================================================

schema = StructType([
    StructField("nama_dataset", StringType(), False),
    StructField("nama_pemeriksaan", StringType(), False),
    StructField("nilai_aktual", LongType(), False),
    StructField("nilai_harapan", StringType(), False),
    StructField("status", StringType(), False),
    StructField("keterangan", StringType(), False)
])

quality_df = spark.createDataFrame(results, schema)

quality_df = quality_df.withColumn(
    "waktu_pemeriksaan_utc",
    F.current_timestamp()
)

quality_df.write.mode("overwrite").parquet(OUTPUT)


# ==================================================
# 13. RINGKASAN
# ==================================================

print("\n===== HASIL GOLD DATA QUALITY =====")

quality_df.orderBy(
    "nama_pemeriksaan"
).show(100, truncate=False)

print("\n===== RINGKASAN STATUS =====")

quality_df.groupBy("status") \
    .count() \
    .show()

print("Output:", OUTPUT)
print("===== GOLD DATA QUALITY SELESAI =====")

spark.stop()
