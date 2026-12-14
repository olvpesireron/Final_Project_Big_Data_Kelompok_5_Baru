
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT = BASE_DIR / "data" / "bronze" / "osm_usaha"

spark = (
    SparkSession.builder
    .appName("Audit Kandidat UMKM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    df = spark.read.parquet(str(INPUT))

    amenity = F.element_at("tag", "amenity")
    shop = F.element_at("tag", "shop")
    craft = F.element_at("tag", "craft")

    hasil = (
        df
        .withColumn(
            "kategori_umkm",
            F.when(
                amenity.isin("restaurant", "fast_food"),
                "Warung makan"
            )
            .when(
                amenity == "cafe",
                "Kedai kopi"
            )
            .when(
                shop.isin("convenience", "general", "kiosk"),
                "Toko kelontong"
            )
            .when(
                shop == "laundry",
                "Laundry"
            )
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
            .when(
                shop == "hairdresser",
                "Pangkas rambut"
            )
            .when(
                shop == "bakery",
                "Toko roti dan kue"
            )
            .when(
                craft == "caterer",
                "Katering"
            )
            .when(
                shop.isin("building_materials", "doityourself"),
                "Toko bangunan"
            )
            .when(
                shop == "clothes",
                "Toko pakaian"
            )
            .otherwise(None)
        )
    )

    kandidat = hasil.filter(
        F.col("kategori_umkm").isNotNull()
    )

    print("\nTOTAL OBJEK USAHA BRONZE:")
    print(df.count())

    print("\nTOTAL KANDIDAT UMKM:")
    print(kandidat.count())

    print("\nDISTRIBUSI KATEGORI:")
    (
        kandidat
        .groupBy("kategori_umkm")
        .count()
        .orderBy(F.desc("count"))
        .show(20, truncate=False)
    )

    print("\nKANDIDAT TANPA NAMA:")
    print(
        kandidat
        .filter(
            F.col("nama").isNull() |
            (F.trim(F.col("nama")) == "")
        )
        .count()
    )

    print("\nDISTRIBUSI GEOMETRY:")
    (
        kandidat
        .groupBy("geometry_type")
        .count()
        .orderBy(F.desc("count"))
        .show(truncate=False)
    )

    print("\nCONTOH KANDIDAT:")
    (
        kandidat
        .select(
            "osm_id",
            "nama",
            "kategori_umkm",
            "geometry_type",
            "lat",
            "lon"
        )
        .show(30, truncate=False)
    )

finally:
    spark.stop()
