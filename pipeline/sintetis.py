
import os
import json

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, DoubleType
from pyspark.sql.window import Window

from shapely.geometry import shape
import h3


# ==================================================
# 1. KONFIGURASI
# ==================================================

INPUT_BANGUNAN = "data/landing/osm/bangunan.geojsonseq"

OUTPUT_UMKM = "data/bronze/umkm_mitra"
OUTPUT_KOTOR = "data/label/kotor.parquet"

JUMLAH_UMKM = 500
SEED = 42

JENIS_USAHA = [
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


# ==================================================
# 2. MEMBUAT SPARK SESSION
# ==================================================

spark = (
    SparkSession.builder
    .appName("Generator-UMKM-Sintetis")
    .master("local[*]")
    .config("spark.sql.shuffle.partitions", "8")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


# ==================================================
# 3. MEMERIKSA FILE INPUT
# ==================================================

if not os.path.exists(INPUT_BANGUNAN):
    raise FileNotFoundError(
        f"File bangunan tidak ditemukan: {INPUT_BANGUNAN}"
    )

print("Membaca data bangunan OSM...")


# ==================================================
# 4. MEMBACA GEOJSONSEQ
# ==================================================

# Baca GeoJSONSeq sebagai teks mentah agar struktur koordinat
# Point, LineString, dan MultiPolygon tidak rusak akibat inferensi schema Spark.

raw = spark.read.text(INPUT_BANGUNAN)

print("Jumlah objek bangunan:", raw.count())

# ==================================================
# 5. MENGAMBIL TITIK TENGAH BANGUNAN
# ==================================================

schema_titik = StructType([
    StructField("lat", DoubleType(), True),
    StructField("lon", DoubleType(), True)
])

@F.udf(schema_titik)
def ambil_centroid(feature_json):
    if feature_json is None:
        return None

    try:
        # GeoJSONSeq dapat memiliki karakter Record Separator (\x1e).
        feature_json = feature_json.lstrip("\x1e")

        feature = json.loads(feature_json)
        geometry = feature.get("geometry")

        if geometry is None:
            return None

        geom = shape(geometry)

        if geom.is_empty:
            return None

        titik = geom.centroid

        return (float(titik.y), float(titik.x))

    except Exception:
        return None

bangunan = (
    raw
    .withColumn("titik", ambil_centroid(F.col("value")))
    .select(
        F.col("titik.lat").alias("lat"),
        F.col("titik.lon").alias("lon")
    )
    .where(
        F.col("lat").isNotNull() &
        F.col("lon").isNotNull()
    )
)

print("Jumlah bangunan dengan titik valid:", bangunan.count())


# ==================================================
# 6. MEMBERIKAN INDEKS H3 RESOLUSI 8
# ==================================================

@F.udf("string")
def hitung_h3(lat, lon):
    if lat is None or lon is None:
        return None

    return h3.latlng_to_cell(
        float(lat),
        float(lon),
        8
    )


bangunan_h3 = (
    bangunan
    .withColumn(
        "h3_8",
        hitung_h3("lat", "lon")
    )
    .where(F.col("h3_8").isNotNull())
)

print("Jumlah sel H3:", bangunan_h3.select("h3_8").distinct().count())


# ==================================================
# 7. MENGHITUNG KEPADATAN BANGUNAN PER SEL
# ==================================================

kepadatan = (
    bangunan_h3
    .groupBy("h3_8")
    .agg(
        F.count("*").alias("jumlah_bangunan")
    )
)

print("Distribusi kepadatan bangunan berhasil dibuat.")


# ==================================================
# 8. MEMILIH LOKASI UMKM SECARA ACAK
# ==================================================

# Pengambilan acak dari titik bangunan membuat sel
# dengan jumlah bangunan lebih banyak lebih berpeluang
# terpilih.

lokasi = (
    bangunan_h3
    .join(kepadatan, "h3_8", "inner")
    .orderBy(F.rand(SEED))
    .limit(JUMLAH_UMKM)
    .withColumn(
        "id_umkm",
        F.row_number().over(
            Window.orderBy(F.col("h3_8"), F.col("lat"), F.col("lon"))
        )
    )
)

if lokasi.count() < JUMLAH_UMKM:
    raise ValueError(
        "Jumlah titik bangunan valid kurang dari jumlah UMKM yang diminta."
    )


# ==================================================
# 9. MEMBUAT ATRIBUT UMKM SINTETIS
# ==================================================

jenis_array = F.array(
    *[F.lit(j) for j in JENIS_USAHA]
)

umkm = (
    lokasi
    .withColumn(
        "jenis_usaha",
        F.element_at(
            jenis_array,
            (F.floor(F.rand(SEED + 1) * len(JENIS_USAHA)) + 1).cast("int")
        )
    )
    .withColumn(
        "nama_umkm",
        F.concat(
            F.lit("UMKM Sintetis "),
            F.lpad(F.col("id_umkm").cast("string"), 4, "0")
        )
    )
    .withColumn(
        "tanggal_buka",
        F.date_sub(
            F.current_date(),
            (F.floor(F.rand(SEED + 2) * 3650)).cast("int")
        )
    )
    .withColumn(
        "modal_awal",
        (
            F.floor(F.rand(SEED + 3) * 95000000) + 5000000
        ).cast("long")
    )
    .select(
        "id_umkm",
        "nama_umkm",
        "jenis_usaha",
        "lat",
        "lon",
        "h3_8",
        "tanggal_buka",
        "modal_awal",
        "jumlah_bangunan"
    )
)


# ==================================================
# 10. MENYISIPKAN DATA KOTOR SEKITAR 1%
# ==================================================

umkm = (
    umkm
    .withColumn(
        "is_kotor",
        F.rand(SEED + 4) < 0.01
    )
    .withColumn(
        "modal_awal",
        F.when(
            F.col("is_kotor"),
            F.lit(-1)
        ).otherwise(F.col("modal_awal"))
    )
)

data_kotor = (
    umkm
    .where(F.col("is_kotor"))
)

data_valid_dan_kotor = umkm.drop("is_kotor")


# ==================================================
# 11. MENYIMPAN DATA
# ==================================================

os.makedirs("data/bronze", exist_ok=True)
os.makedirs("data/label", exist_ok=True)

(
    data_valid_dan_kotor
    .write
    .mode("overwrite")
    .parquet(OUTPUT_UMKM)
)

(
    data_kotor
    .write
    .mode("overwrite")
    .parquet(OUTPUT_KOTOR)
)


# ==================================================
# 12. MENAMPILKAN RINGKASAN
# ==================================================

print("\n===== HASIL GENERATOR UMKM =====")

print("Total UMKM:", data_valid_dan_kotor.count())
print("Jumlah data kotor:", data_kotor.count())

print("\nDistribusi jenis usaha:")

(
    data_valid_dan_kotor
    .groupBy("jenis_usaha")
    .count()
    .orderBy(F.desc("count"))
    .show(truncate=False)
)

print("\nContoh data UMKM:")

data_valid_dan_kotor.show(10, truncate=False)

print("\nGenerator UMKM selesai.")

spark.stop()
