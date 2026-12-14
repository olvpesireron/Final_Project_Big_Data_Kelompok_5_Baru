
from pathlib import Path
from collections import Counter
import csv

from pyspark.sql import SparkSession, functions as F


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_BRONZE = BASE_DIR / "data" / "bronze" / "osm_usaha"
INPUT_VALIDASI = BASE_DIR / "data" / "audit" / "validasi_way_area.csv"
OUTPUT = BASE_DIR / "data" / "silver" / "silver_osm_usaha"


def baca_pasangan_valid():
    with open(
        INPUT_VALIDASI,
        newline="",
        encoding="utf-8-sig"
    ) as file:
        rows = [
            row for row in csv.DictReader(file)
            if row["status_validasi"] == "DUPLIKASI_TERVERIFIKASI"
        ]

    # Validasi satu lawan satu agar tidak terjadi penghapusan
    # objek yang terlibat dalam beberapa pasangan.
    frekuensi = Counter()

    pasangan = []

    for row in rows:
        id1 = row["osm_id_1"]
        id2 = row["osm_id_2"]

        if id1.startswith("w") and id2.startswith("a"):
            way_id, area_id = id1, id2
        elif id2.startswith("w") and id1.startswith("a"):
            way_id, area_id = id2, id1
        else:
            raise ValueError(
                f"Pasangan bukan way-area: {id1}, {id2}"
            )

        if int(area_id[1:]) != 2 * int(way_id[1:]):
            raise ValueError(
                f"ID way-area tidak konsisten: {way_id}, {area_id}"
            )

        frekuensi[way_id] += 1
        frekuensi[area_id] += 1

        pasangan.append((way_id, area_id))

    objek_berulang = [
        osm_id for osm_id, jumlah in frekuensi.items()
        if jumlah > 1
    ]

    if objek_berulang:
        raise ValueError(
            "Ada objek yang muncul di lebih dari satu pasangan. "
            f"Contoh: {objek_berulang[:10]}"
        )

    return pasangan


spark = (
    SparkSession.builder
    .appName("Build Silver OSM Usaha")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    pasangan = baca_pasangan_valid()

    print("Pasangan tervalidasi:", len(pasangan))
    print("Objek yang terlibat:", len(pasangan) * 2)

    mapping = spark.createDataFrame(
        pasangan,
        ["way_id", "area_id"]
    )

    df = spark.read.parquet(str(INPUT_BRONZE))

    amenity = F.element_at("tag", "amenity")
    shop = F.element_at("tag", "shop")
    craft = F.element_at("tag", "craft")

    # Pemetaan 12 kategori UMKM.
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
    )

    # Pastikan seluruh ID pasangan ditemukan di Bronze.
    id_diperlukan = [
        osm_id
        for pair in pasangan
        for osm_id in pair
    ]

    ditemukan = (
        df.filter(F.col("osm_id").isin(*id_diperlukan))
        .select("osm_id")
        .distinct()
        .count()
    )

    if ditemukan != len(id_diperlukan):
        raise ValueError(
            f"ID pasangan yang ditemukan {ditemukan}, "
            f"seharusnya {len(id_diperlukan)}."
        )

    # Ambil tag way untuk digabungkan ke area.
    way_tags = (
        df.select(
            F.col("osm_id").alias("way_id"),
            F.col("tag").alias("tag_way")
        )
    )

    area_tags = (
        mapping
        .join(way_tags, on="way_id", how="inner")
        .select("area_id", "tag_way")
    )

    # Gabungkan tag: nilai area diprioritaskan.
    hasil = (
        kandidat.alias("c")
        .join(mapping.alias("m"),
              F.col("c.osm_id") == F.col("m.area_id"),
              "left")
        .join(area_tags.alias("t"),
              F.col("c.osm_id") == F.col("t.area_id"),
              "left")
        .filter(
            ~F.col("c.osm_id").isin(
                *[way_id for way_id, area_id in pasangan]
            )
        )
        .withColumn(
            "tag",
            F.when(
                F.col("t.tag_way").isNotNull(),
                F.map_zip_with(
                    F.col("c.tag"),
                    F.col("t.tag_way"),
                    lambda key, area_value, way_value:
                        F.coalesce(area_value, way_value)
                )
            ).otherwise(F.col("c.tag"))
        )
        .withColumn(
            "osm_id_way_sumber",
            F.col("m.way_id")
        )
        .select(
            F.col("c.osm_id").alias("osm_id"),
            "osm_id_way_sumber",
            F.col("c.nama").alias("nama"),
            "kategori_umkm",
            "tag",
            F.col("c.geometry_type").alias("geometry_type"),
            F.col("c.lat").alias("lat"),
            F.col("c.lon").alias("lon"),
            F.col("c.geometry_wkt").alias("geometry_wkt")
        )
    )

    total_awal = kandidat.count()
    total_akhir = hasil.count()

    if total_akhir != total_awal - len(pasangan):
        raise ValueError(
            "Jumlah hasil tidak sesuai dengan jumlah pasangan "
            "yang dihapus. Periksa relasi join."
        )

    # Simpan Silver sebagai Parquet.
    (
        hasil
        .write
        .mode("overwrite")
        .parquet(str(OUTPUT))
    )

    print("\n===== HASIL SILVER OSM USAHA =====")
    print("Kandidat sebelum deduplikasi:", total_awal)
    print("Pasangan duplikasi tervalidasi:", len(pasangan))
    print("Objek way yang dikeluarkan:", len(pasangan))
    print("Record Silver:", total_akhir)
    print("Output:", OUTPUT)

    print("\nDISTRIBUSI KATEGORI:")
    hasil.groupBy("kategori_umkm").count() \
        .orderBy(F.desc("count")) \
        .show(20, truncate=False)

finally:
    spark.stop()
