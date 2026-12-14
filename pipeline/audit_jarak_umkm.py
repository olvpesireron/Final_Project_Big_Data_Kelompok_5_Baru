
from pathlib import Path
from itertools import combinations
from collections import defaultdict
import csv
import re
import unicodedata
import math

from pyspark.sql import SparkSession, functions as F
from pyproj import Transformer

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT = BASE_DIR / "data" / "bronze" / "osm_usaha"
OUTPUT = BASE_DIR / "data" / "audit" / "pasangan_duplikat_umkm.csv"

BATAS_JARAK_METER = 30

# Proyeksi UTM zona 48S untuk wilayah Bandung
transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32748",
    always_xy=True
)

NAMA_GENERIK = {
    "toko",
    "warung",
    "kios",
    "minimarket",
    "restoran",
    "cafe",
    "coffee shop",
    "toko sembako"
}


def normalisasi_nama(nama):
    if not nama:
        return None

    nama = unicodedata.normalize("NFKC", nama)
    nama = nama.lower().strip()
    nama = re.sub(r"\s+", " ", nama)

    return nama or None


spark = (
    SparkSession.builder
    .appName("Audit Jarak Duplikasi UMKM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    df = spark.read.parquet(str(INPUT))

    amenity = F.element_at("tag", "amenity")
    shop = F.element_at("tag", "shop")
    craft = F.element_at("tag", "craft")

    kandidat = (
        df
        .withColumn(
            "kategori_umkm",
            F.when(
                amenity.isin("restaurant", "fast_food"),
                "Warung makan"
            )
            .when(amenity == "cafe", "Kedai kopi")
            .when(
                shop.isin("convenience", "general", "kiosk"),
                "Toko kelontong"
            )
            .when(shop == "laundry", "Laundry")
            .when(
                shop.isin("motorcycle_repair", "car_repair"),
                "Bengkel motor"
            )
            .when(
                shop == "mobile_phone",
                "Konter pulsa dan aksesori HP"
            )
            .when(
                shop == "copyshop",
                "Fotokopi dan percetakan"
            )
            .when(
                craft.isin("print_shop", "printer", "printing"),
                "Fotokopi dan percetakan"
            )
            .when(shop == "hairdresser", "Pangkas rambut")
            .when(shop == "bakery", "Toko roti dan kue")
            .when(craft == "caterer", "Katering")
            .when(
                shop.isin("building_materials", "doityourself"),
                "Toko bangunan"
            )
            .when(shop == "clothes", "Toko pakaian")
        )
        .filter(F.col("kategori_umkm").isNotNull())
        .select(
            "osm_id",
            "nama",
            "kategori_umkm",
            "geometry_type",
            "lat",
            "lon"
        )
    )

    # Data yang digunakan hanya kandidat dengan nama dan koordinat valid.
    rows = kandidat.collect()

    kelompok = defaultdict(list)
    nama_generik_rows = []

    for row in rows:
        nama = normalisasi_nama(row["nama"])

        if (
            nama is None
            or row["lat"] is None
            or row["lon"] is None
        ):
            continue

        if nama in NAMA_GENERIK:
            nama_generik_rows.append(row)
            continue

        x, y = transformer.transform(
            float(row["lon"]),
            float(row["lat"])
        )

        key = (nama, row["kategori_umkm"])

        kelompok[key].append({
            "osm_id": row["osm_id"],
            "nama": row["nama"],
            "kategori": row["kategori_umkm"],
            "geometry_type": row["geometry_type"],
            "x": x,
            "y": y
        })

    pasangan = []

    for (nama_normal, kategori), anggota in kelompok.items():
        if len(anggota) < 2:
            continue

        for a, b in combinations(anggota, 2):
            jarak = math.sqrt(
                (a["x"] - b["x"]) ** 2
                + (a["y"] - b["y"]) ** 2
            )

            if jarak <= BATAS_JARAK_METER:
                pasangan.append({
                    "nama_normal": nama_normal,
                    "kategori_umkm": kategori,
                    "osm_id_1": a["osm_id"],
                    "osm_id_2": b["osm_id"],
                    "nama_1": a["nama"],
                    "nama_2": b["nama"],
                    "geometry_1": a["geometry_type"],
                    "geometry_2": b["geometry_type"],
                    "jarak_meter": round(jarak, 2)
                })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    kolom = [
        "nama_normal",
        "kategori_umkm",
        "osm_id_1",
        "osm_id_2",
        "nama_1",
        "nama_2",
        "geometry_1",
        "geometry_2",
        "jarak_meter"
    ]

    with open(
        OUTPUT,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=kolom)
        writer.writeheader()
        writer.writerows(pasangan)

    print("\n===== HASIL AUDIT JARAK =====")
    print("Total kandidat UMKM:", len(rows))
    print("Kelompok nama dan kategori:", len(kelompok))
    print("Pasangan dalam radius 30 meter:", len(pasangan))
    print("Objek dengan nama generik:", len(nama_generik_rows))
    print("File audit:", OUTPUT)

    print("\n10 PASANGAN TERDEKAT:")
    for item in sorted(
        pasangan,
        key=lambda x: x["jarak_meter"]
    )[:10]:
        print(item)

finally:
    spark.stop()
