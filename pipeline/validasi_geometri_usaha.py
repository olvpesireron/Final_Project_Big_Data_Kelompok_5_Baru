import json
import os

from shapely.geometry import shape
from shapely import wkt, wkb
from shapely.ops import unary_union

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T
from pyspark import SparkFiles


# ==================================================
# 1. KONFIGURASI
# ==================================================

BASE = os.path.expanduser(
    "~/Final_Project_Big_Data_Kelompok_5_Baru"
)

INPUT = f"{BASE}/data/silver/silver_osm_usaha_h3"

BOUNDARY_FILE = (
    f"{BASE}/data/raw/kota_bandung_boundary_2d.geojson"
)

OUTPUT_LOLOS = (
    f"{BASE}/data/silver/silver_osm_usaha_bandung_geometri_lolos"
)

OUTPUT_AUDIT = (
    f"{BASE}/data/audit/validasi_geometri_usaha"
)


# ==================================================
# 2. BACA BATAS ADMINISTRATIF BIG
# ==================================================

with open(BOUNDARY_FILE, "r", encoding="utf-8") as file:
    geojson = json.load(file)

if geojson["type"] == "FeatureCollection":
    geometries = [
        shape(feature["geometry"])
        for feature in geojson["features"]
        if feature.get("geometry") is not None
    ]
elif geojson["type"] == "Feature":
    geometries = [shape(geojson["geometry"])]
else:
    geometries = [shape(geojson)]

boundary = unary_union(geometries)

if boundary.is_empty:
    raise ValueError("Geometri batas administratif kosong.")

if not boundary.is_valid:
    raise ValueError(
        "Geometri batas administratif tidak valid. "
        "Perlu pemeriksaan sebelum melanjutkan."
    )

print("===== BATAS ADMINISTRATIF =====")
print("Tipe geometri:", boundary.geom_type)
print("Valid:", boundary.is_valid)
print("Bounds:", boundary.bounds)


# ==================================================
# 3. INISIALISASI SPARK
# ==================================================

spark = (
    SparkSession.builder
    .appName("Validasi Geometri Usaha Bandung")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

boundary_broadcast = spark.sparkContext.broadcast(
    boundary.wkb
)


# ==================================================
# 4. FUNGSI PEMERIKSAAN GEOMETRI
# ==================================================

@F.udf(T.StringType())
def klasifikasi_geometri(geometry_wkt):

    if geometry_wkt is None:
        return "GEOMETRI_KOSONG"

    try:
        geom = wkt.loads(geometry_wkt)

        if geom.is_empty:
            return "GEOMETRI_KOSONG"

        if not geom.is_valid:
            return "GEOMETRI_TIDAK_VALID"

        batas = wkb.loads(boundary_broadcast.value)

        # Seluruh geometri berada di dalam atau
        # menyentuh batas administratif.
        if batas.covers(geom):
            return "SELURUH_GEOMETRI_DALAM"

        # Geometri bersinggungan dengan wilayah,
        # tetapi sebagian berada di luar.
        elif batas.intersects(geom):
            return "GEOMETRI_MEMOTONG_BATAS"

        # Tidak bersinggungan dengan wilayah.
        else:
            return "GEOMETRI_DI_LUAR"

    except Exception:
        return "GAGAL_DIPROSES"


# ==================================================
# 5. BACA DATA SILVER
# ==================================================

df = spark.read.parquet(INPUT)

print("\n===== DATA INPUT =====")
print("Total record:", df.count())

if "geometry_wkt" not in df.columns:
    raise ValueError("Kolom geometry_wkt tidak ditemukan.")


# ==================================================
# 6. JALANKAN VALIDASI
# ==================================================

hasil = df.withColumn(
    "status_geometri",
    klasifikasi_geometri(F.col("geometry_wkt"))
)

print("\n===== HASIL VALIDASI GEOMETRI =====")

hasil.groupBy("status_geometri") \
    .count() \
    .orderBy("status_geometri") \
    .show(truncate=False)


# ==================================================
# 7. HITUNG HASIL VALIDASI
# ==================================================

total = hasil.count()

lolos = hasil.filter(
    F.col("status_geometri") == "SELURUH_GEOMETRI_DALAM"
).count()

audit = hasil.filter(
    F.col("status_geometri") != "SELURUH_GEOMETRI_DALAM"
).count()

print("\n===== RINGKASAN =====")
print("Total record:", total)
print("Seluruh geometri di dalam:", lolos)
print("Perlu audit:", audit)


# ==================================================
# 8. TAMPILKAN SAMPEL AUDIT
# ==================================================

print("\n===== CONTOH OBJEK UNTUK AUDIT =====")

hasil.filter(
    F.col("status_geometri") != "SELURUH_GEOMETRI_DALAM"
).select(
    "osm_id",
    "nama",
    "kategori_umkm",
    "geometry_type",
    "lat",
    "lon",
    "status_geometri"
).show(30, truncate=False)


# ==================================================
# 9. SIMPAN HASIL
# ==================================================

# Seluruh hasil validasi disimpan untuk dokumentasi.
hasil.write.mode("overwrite").parquet(OUTPUT_AUDIT)

# Hanya geometri yang seluruhnya berada di dalam
# batas administratif yang diteruskan sebagai data lolos.
hasil.filter(
    F.col("status_geometri") == "SELURUH_GEOMETRI_DALAM"
).drop(
    "status_geometri"
).write.mode("overwrite").parquet(OUTPUT_LOLOS)


# ==================================================
# 10. SELESAI
# ==================================================

print("\n===== VALIDASI GEOMETRI SELESAI =====")
print("Output lolos:", OUTPUT_LOLOS)
print("Output audit:", OUTPUT_AUDIT)

spark.stop()
