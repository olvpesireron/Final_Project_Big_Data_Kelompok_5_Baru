
import h3
import geopandas as gpd
import pandas as pd

from shapely.geometry import Polygon
from shapely import make_valid
from shapely.ops import unary_union

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
)


INPUT_H3 = "data/silver/silver_indeks_h3_usaha"
INPUT_ADMIN = "data/raw/batas_admin_desa_kelurahan_big.geojson"
OUTPUT = "data/silver/silver_wilayah_h3_res6"

CRS_METRIK = "EPSG:32748"

spark = (
    SparkSession.builder
    .appName("BuildSilverWilayahH3Res6")
    .getOrCreate()
)

try:
    print("===== MEMBACA DATA H3 RES6 =====")

    df_h3 = spark.read.parquet(INPUT_H3)

    cells = [
        row["h3_res6"]
        for row in (
            df_h3.select("h3_res6")
            .distinct()
            .orderBy("h3_res6")
            .collect()
        )
    ]

    print("Jumlah H3 res6:", len(cells))

    if len(cells) != 10:
        raise ValueError(
            f"Jumlah H3 res6 seharusnya 10, ditemukan {len(cells)}"
        )

    print("\n===== MEMBACA BATAS ADMINISTRASI BIG =====")

    admin = gpd.read_file(INPUT_ADMIN)

    required = [
        "WADMKD",
        "WADMKC",
        "WADMKK",
        "KDEPUM",
        "KDCPUM",
        "geometry",
    ]

    for col in required:
        if col not in admin.columns:
            raise ValueError(f"Kolom {col} tidak ditemukan")

    if admin.crs is None:
        raise ValueError("CRS batas administrasi tidak tersedia")

    admin = admin[required].copy()

    admin = admin.dropna(
        subset=["WADMKD", "WADMKC", "WADMKK", "geometry"]
    )

    admin = admin.to_crs(CRS_METRIK)

    admin["geometry"] = admin.geometry.apply(make_valid)

    admin = admin[
        admin.geometry.notna()
        & ~admin.geometry.is_empty
    ].copy()

    # Pastikan data yang dipakai hanya wilayah Kota Bandung.
    admin = admin[
        admin["WADMKK"].astype(str).str.strip().str.lower()
        == "kota bandung"
    ].copy()

    if admin.empty:
        raise ValueError("Poligon Kota Bandung tidak ditemukan")

    # Gabungkan seluruh poligon kelurahan untuk membentuk
    # batas cakupan Kota Bandung.
    geometri_kota = unary_union(admin.geometry.tolist())

    print("Jumlah poligon administrasi:", len(admin))
    print("Jumlah kecamatan:", admin["KDCPUM"].nunique())
    print("Jumlah kelurahan:", admin["KDEPUM"].nunique())

    print("\n===== PEMETAAN H3 RES6 =====")

    hasil = []

    for cell in cells:

        # Membentuk poligon H3 dalam EPSG:4326.
        boundary = h3.cell_to_boundary(cell)

        polygon = Polygon([
            (lon, lat)
            for lat, lon in boundary
        ])

        cell_gdf = gpd.GeoDataFrame(
            {"h3_res6": [cell]},
            geometry=[polygon],
            crs="EPSG:4326",
        ).to_crs(CRS_METRIK)

        cell_polygon = cell_gdf.geometry.iloc[0]

        luas_sel = cell_polygon.area

        # Hitung bagian sel yang masuk Kota Bandung.
        irisan_kota = cell_polygon.intersection(geometri_kota)

        luas_dalam_kota = irisan_kota.area

        if luas_dalam_kota <= 0:
            raise ValueError(
                f"H3 {cell} tidak memiliki irisan dengan Kota Bandung"
            )

        # Hitung irisan setiap kelurahan dengan sel H3.
        kandidat = admin[
            admin.geometry.intersects(cell_polygon)
        ].copy()

        kandidat["luas_irisan_m2"] = kandidat.geometry.apply(
            lambda geom: geom.intersection(cell_polygon).area
        )

        kandidat = kandidat[
            kandidat["luas_irisan_m2"] > 0
        ].copy()

        if kandidat.empty:
            raise ValueError(
                f"Tidak ada kelurahan yang beririsan dengan {cell}"
            )

        # Agregasi total luas irisan berdasarkan kecamatan.
        agregat_kecamatan = (kandidat.groupby("KDCPUM", dropna=False)
                             .agg(luas_irisan_kecamatan_m2=("luas_irisan_m2", "sum"),nama_kecamatan=("WADMKC", "first"),)
                             .reset_index()
                             )

        # Urutkan kecamatan berdasarkan luas irisan terbesar.
        agregat_kecamatan = agregat_kecamatan.sort_values(
            ["luas_irisan_kecamatan_m2", "KDCPUM"],
            ascending=[False, True],
        )

        kecamatan_terpilih = agregat_kecamatan.iloc[0]

        kode_kecamatan = str(
            kecamatan_terpilih["KDCPUM"]
        )

        luas_irisan_kecamatan = float(
            kecamatan_terpilih["luas_irisan_kecamatan_m2"]
        )

        # Ambil kelurahan terbesar hanya dari kecamatan terpilih.
        kandidat_kelurahan = kandidat[
            kandidat["KDCPUM"].astype(str) == kode_kecamatan
        ].copy()

        kandidat_kelurahan = kandidat_kelurahan.sort_values(
            ["luas_irisan_m2", "KDEPUM"],
            ascending=[False, True],
            na_position="last",
        )

        kelurahan_terpilih = kandidat_kelurahan.iloc[0]

        luas_irisan_kelurahan = float(
            kelurahan_terpilih["luas_irisan_m2"]
        )

        # Menghitung tiga metrik kualitas pemetaan.
        persentase_cakupan_kota = (
            luas_dalam_kota / luas_sel * 100
        )

        persentase_dominasi_kecamatan = (
            luas_irisan_kecamatan / luas_dalam_kota * 100
        )

        persentase_dominasi_kelurahan = (
            luas_irisan_kelurahan / luas_dalam_kota * 100
        )

        lat, lon = h3.cell_to_latlng(cell)

        hasil.append({
            "h3_res6": cell,

            "kode_kecamatan": kode_kecamatan,
            "nama_kecamatan": str(
                kecamatan_terpilih["nama_kecamatan"]
                ),

            "kode_kelurahan": str(
                kelurahan_terpilih["KDEPUM"]
            ),
            "nama_kelurahan": str(
                kelurahan_terpilih["WADMKD"]
            ),

            "lat": float(lat),
            "lon": float(lon),

            "luas_sel_m2": float(luas_sel),
            "luas_dalam_kota_m2": float(luas_dalam_kota),
            "luas_irisan_kecamatan_m2": luas_irisan_kecamatan,
            "luas_irisan_kelurahan_m2": luas_irisan_kelurahan,

            "persentase_cakupan_kota": float(
                persentase_cakupan_kota
            ),
            "persentase_dominasi_kecamatan": float(
                persentase_dominasi_kecamatan
            ),
            "persentase_dominasi_kelurahan": float(
                persentase_dominasi_kelurahan
            ),
        })

        print(
            f"{cell} | "
            f"{kandidat_kelurahan.iloc[0]['WADMKC']} | "
            f"{kelurahan_terpilih['WADMKD']} | "
            f"Cakupan kota: {persentase_cakupan_kota:.2f}% | "
            f"Dominasi kecamatan: "
            f"{persentase_dominasi_kecamatan:.2f}% | "
            f"Dominasi kelurahan: "
            f"{persentase_dominasi_kelurahan:.2f}%"
        )

    print("\n===== MENYIMPAN DATA SILVER RES6 =====")

    schema = StructType([
        StructField("h3_res6", StringType(), False),
        StructField("kode_kecamatan", StringType(), True),
        StructField("nama_kecamatan", StringType(), True),
        StructField("kode_kelurahan", StringType(), True),
        StructField("nama_kelurahan", StringType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lon", DoubleType(), True),
        StructField("luas_sel_m2", DoubleType(), True),
        StructField("luas_dalam_kota_m2", DoubleType(), True),
        StructField("luas_irisan_kecamatan_m2", DoubleType(), True),
        StructField("luas_irisan_kelurahan_m2", DoubleType(), True),
        StructField("persentase_cakupan_kota", DoubleType(), True),
        StructField("persentase_dominasi_kecamatan", DoubleType(), True),
        StructField("persentase_dominasi_kelurahan", DoubleType(), True),
    ])

    result = spark.createDataFrame(hasil, schema=schema)

    result.write.mode("overwrite").parquet(OUTPUT)

    print("\n===== VALIDASI SILVER WILAYAH H3 RES6 =====")

    saved = spark.read.parquet(OUTPUT)

    print("Jumlah record:", saved.count())

    print(
        "Jumlah H3 res6 unik:",
        saved.select("h3_res6").distinct().count()
    )

    from pyspark.sql import functions as F

    kolom_wajib = [
        "h3_res6",
        "kode_kecamatan",
        "nama_kecamatan",
        "kode_kelurahan",
        "nama_kelurahan",
        "persentase_cakupan_kota",
        "persentase_dominasi_kecamatan",
        "persentase_dominasi_kelurahan",
    ]

    print("\nPemeriksaan null:")
    saved.select([
        F.count(
            F.when(F.col(c).isNull(), c)
        ).alias(c)
        for c in kolom_wajib
    ]).show(truncate=False)

    print("\nPemeriksaan duplikat H3:")
    (
        saved.groupBy("h3_res6")
        .count()
        .filter(F.col("count") > 1)
        .show(truncate=False)
    )

    print("\nHasil pemetaan:")
    saved.orderBy("h3_res6").show(20, truncate=False)

    print("\nOutput:", OUTPUT)

finally:
    spark.stop()
