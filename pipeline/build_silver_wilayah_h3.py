
from pathlib import Path

import geopandas as gpd
import h3
import pandas as pd

from shapely.geometry import Polygon
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


# ============================================================
# KONFIGURASI
# ============================================================

INPUT_H3 = "data/silver/silver_indeks_h3_usaha"
INPUT_ADMIN = "data/raw/batas_admin_desa_kelurahan_big.geojson"
OUTPUT = "data/silver/silver_wilayah_h3"

CRS_SOURCE = "EPSG:4326"
CRS_PROJECTED = "EPSG:32748"

EXPECTED_H3 = 184


# ============================================================
# 1. MEMBACA DATA H3 UNIK
# ============================================================

print("\n===== 1. MEMBACA DATA H3 =====")

spark = (
    SparkSession.builder
    .appName("BuildSilverWilayahH3")
    .getOrCreate()
)

df_h3 = spark.read.parquet(INPUT_H3)

print("Jumlah data H3:", df_h3.count())
print("Kolom:", df_h3.columns)

required_columns = [
    "h3_res8",
    "h3_res6",
    "center_lat",
    "center_lon"
]

for column in required_columns:
    if column not in df_h3.columns:
        raise ValueError(f"Kolom wajib tidak ditemukan: {column}")

if df_h3.filter(
    F.col("h3_res8").isNull()
    | F.col("h3_res6").isNull()
).count() > 0:
    raise ValueError("Ditemukan H3 res8/res6 kosong.")

if df_h3.groupBy("h3_res8").count().filter(
    F.col("count") > 1
).count() > 0:
    raise ValueError("H3 res8 tidak unik.")

h3_records = [
    row.asDict()
    for row in df_h3.collect()
]

if len(h3_records) != EXPECTED_H3:
    raise ValueError(
        f"Jumlah H3 seharusnya {EXPECTED_H3}, "
        f"tetapi ditemukan {len(h3_records)}."
    )


# ============================================================
# 2. MEMBACA BATAS ADMINISTRASI BIG
# ============================================================

print("\n===== 2. MEMBACA BATAS ADMINISTRASI BIG =====")

admin = gpd.read_file(INPUT_ADMIN)

if admin.crs is None:
    admin = admin.set_crs(CRS_SOURCE)

required_admin_columns = [
    "WADMKD",
    "WADMKC",
    "WADMKK",
    "KDEPUM",
    "KDCPUM"
]

for column in required_admin_columns:
    if column not in admin.columns:
        raise ValueError(
            f"Atribut administrasi tidak ditemukan: {column}"
        )

# Pastikan hanya wilayah Kota Bandung
admin = admin[
    admin["WADMKK"].astype(str).str.strip() == "Kota Bandung"
].copy()

# Hilangkan data administrasi yang tidak lengkap
admin = admin.dropna(
    subset=[
        "WADMKD",
        "WADMKC",
        "KDEPUM",
        "KDCPUM",
        "geometry"
    ]
)

admin = admin[
    (admin["WADMKD"].astype(str).str.strip() != "")
    & (admin["WADMKC"].astype(str).str.strip() != "")
    & (admin["KDEPUM"].astype(str).str.strip() != "")
    & (admin["KDCPUM"].astype(str).str.strip() != "")
].copy()

admin = admin[
    [
        "WADMKD",
        "WADMKC",
        "WADMKK",
        "KDEPUM",
        "KDCPUM",
        "geometry"
    ]
]

# Perbaiki geometri apabila diperlukan
admin["geometry"] = admin.geometry.make_valid()

# Proyeksi ke UTM zona 48S untuk perhitungan luas
admin = admin.to_crs(CRS_PROJECTED)

print("Jumlah poligon administrasi:", len(admin))
print("Jumlah kecamatan:", admin["WADMKC"].nunique())
print("Jumlah kelurahan:", admin["WADMKD"].nunique())


# ============================================================
# 3. MEMBENTUK POLIGON H3 RESOLUSI 8
# ============================================================

print("\n===== 3. MEMBENTUK POLIGON H3 =====")

cell_records = []

for record in h3_records:

    cell = record["h3_res8"]

    if not h3.is_valid_cell(cell):
        raise ValueError(f"H3 tidak valid: {cell}")

    if h3.get_resolution(cell) != 8:
        raise ValueError(f"H3 bukan resolusi 8: {cell}")

    expected_parent = h3.cell_to_parent(cell, 6)

    if expected_parent != record["h3_res6"]:
        raise ValueError(
            f"Relasi parent H3 tidak sesuai: {cell}"
        )

    # H3 menghasilkan koordinat dalam urutan (lat, lon)
    boundary = h3.cell_to_boundary(cell)

    # Shapely membutuhkan urutan (lon, lat)
    polygon = Polygon([
        (lon, lat)
        for lat, lon in boundary
    ])

    cell_records.append({
        "h3_res8": cell,
        "h3_res6": record["h3_res6"],
        "center_lat": record["center_lat"],
        "center_lon": record["center_lon"],
        "geometry": polygon
    })

cells = gpd.GeoDataFrame(
    cell_records,
    geometry="geometry",
    crs=CRS_SOURCE
)

# Gunakan CRS yang sama dengan batas administrasi
cells = cells.to_crs(CRS_PROJECTED)

print("Jumlah poligon H3:", len(cells))


# ============================================================
# 4. PEMETAAN H3 KE KELURAHAN DAN KECAMATAN
# ============================================================

print("\n===== 4. PEMETAAN WILAYAH H3 =====")

admin_index = admin.sindex

results = []

for index, cell_row in cells.iterrows():

    cell_geometry = cell_row.geometry

    # Cari poligon administrasi yang beririsan dengan sel H3
    candidate_indexes = admin_index.query(
        cell_geometry,
        predicate="intersects"
    )

    candidates = []

    for admin_index_position in candidate_indexes:

        admin_row = admin.iloc[int(admin_index_position)]

        intersection = cell_geometry.intersection(
            admin_row.geometry
        )

        intersection_area = intersection.area

        if intersection_area > 0:
            candidates.append({
                "admin": admin_row,
                "intersection_area": intersection_area
            })

    if not candidates:
        raise ValueError(
            "H3 tidak beririsan dengan batas administrasi: "
            + cell_row["h3_res8"]
        )

    # Pilih wilayah dengan luas irisan terbesar.
    # Jika seri, gunakan kode kelurahan sebagai pemecah seri.
    candidates.sort(
        key=lambda item: (
            -item["intersection_area"],
            str(item["admin"]["KDEPUM"])
        )
    )

    best = candidates[0]

    selected_admin = best["admin"]

    cell_area = cell_geometry.area
    overlap_area = best["intersection_area"]

    overlap_percentage = (
        overlap_area / cell_area * 100
        if cell_area > 0
        else 0
    )

    results.append({
        "h3_res8": cell_row["h3_res8"],
        "h3_res6": cell_row["h3_res6"],

        "kode_kecamatan": str(selected_admin["KDCPUM"]),
        "nama_kecamatan": str(selected_admin["WADMKC"]),

        "kode_kelurahan": str(selected_admin["KDEPUM"]),
        "nama_kelurahan": str(selected_admin["WADMKD"]),

        "lat": float(cell_row["center_lat"]),
        "lon": float(cell_row["center_lon"]),

        "luas_irisan_m2": float(overlap_area),
        "persentase_irisan_sel": float(overlap_percentage)
    })

    if len(results) % 25 == 0:
        print(f"Berhasil dipetakan: {len(results)} H3")


# ============================================================
# 5. MEMBUAT DATAFRAME SPARK
# ============================================================

print("\n===== 5. MEMBUAT DATAFRAME =====")

result_pdf = pd.DataFrame(results)

result_spark = spark.createDataFrame(result_pdf)

result_spark = result_spark.select(
    "h3_res8",
    "h3_res6",
    "kode_kecamatan",
    "nama_kecamatan",
    "kode_kelurahan",
    "nama_kelurahan",
    "lat",
    "lon",
    "luas_irisan_m2",
    "persentase_irisan_sel"
)


# ============================================================
# 6. VALIDASI HASIL
# ============================================================

print("\n===== 6. VALIDASI HASIL =====")

total = result_spark.count()

print("Total hasil:", total)

if total != EXPECTED_H3:
    raise ValueError(
        f"Jumlah hasil seharusnya {EXPECTED_H3}, ditemukan {total}"
    )

duplicate_count = (
    result_spark
    .groupBy("h3_res8")
    .count()
    .filter(F.col("count") > 1)
    .count()
)

print("Jumlah H3 duplikat:", duplicate_count)

null_condition = None

for column in [
    "h3_res8",
    "h3_res6",
    "kode_kecamatan",
    "nama_kecamatan",
    "kode_kelurahan",
    "nama_kelurahan",
    "lat",
    "lon"
]:
    condition = F.col(column).isNull()

    null_condition = (
        condition
        if null_condition is None
        else null_condition | condition
    )

null_count = result_spark.filter(null_condition).count()

print("Jumlah record dengan kolom wajib kosong:", null_count)

invalid_parent = result_spark.filter(
    F.col("h3_res8").isNull()
    | F.col("h3_res6").isNull()
).count()

print("Jumlah relasi H3 kosong:", invalid_parent)

result_spark.groupBy(
    "nama_kecamatan"
).count().orderBy(
    "nama_kecamatan"
).show(40, truncate=False)

result_spark.select(
    "h3_res8",
    "nama_kecamatan",
    "nama_kelurahan",
    "persentase_irisan_sel"
).show(10, truncate=False)

if duplicate_count > 0 or null_count > 0 or invalid_parent > 0:
    raise ValueError("Validasi gagal. Output tidak disimpan.")


# ============================================================
# 7. MENYIMPAN SILVER WILAYAH H3
# ============================================================

print("\n===== 7. MENYIMPAN PARQUET =====")

result_spark.write \
    .mode("overwrite") \
    .parquet(OUTPUT)

print("Output:", OUTPUT)
print("Total record tersimpan:", total)

print("\n===== PROSES SELESAI =====")

spark.stop()
