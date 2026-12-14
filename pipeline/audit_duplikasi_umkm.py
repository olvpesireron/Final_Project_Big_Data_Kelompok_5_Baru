
from pathlib import Path
from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT = BASE_DIR / "data" / "bronze" / "osm_usaha"

spark = (
    SparkSession.builder
    .appName("Audit Duplikasi UMKM")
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
    )

    kandidat = kandidat.withColumn(
        "nama_normal",
        F.lower(
            F.trim(
                F.regexp_replace(
                    F.col("nama"),
                    r"\s+",
                    " "
                )
            )
        )
    )

    bernama = kandidat.filter(
        F.col("nama_normal").isNotNull()
        & (F.col("nama_normal") != "")
    )

    print("\nJUMLAH KANDIDAT:")
    print(kandidat.count())

    print("\nJUMLAH KANDIDAT DENGAN NAMA:")
    print(bernama.count())

    print("\nJUMLAH NAMA UNIK:")
    print(bernama.select("nama_normal").distinct().count())

    print("\nNAMA YANG MUNCUL LEBIH DARI SEKALI:")
    (
        bernama
        .groupBy("nama_normal")
        .agg(
            F.count("*").alias("jumlah"),
            F.collect_list("osm_id").alias("daftar_osm_id")
        )
        .filter(F.col("jumlah") > 1)
        .orderBy(F.desc("jumlah"))
        .show(30, truncate=False)
    )

    print("\nDUPLIKASI NAMA DAN KATEGORI:")
    (
        bernama
        .groupBy("nama_normal", "kategori_umkm")
        .count()
        .filter(F.col("count") > 1)
        .orderBy(F.desc("count"))
        .show(30, truncate=False)
    )

finally:
    spark.stop()
