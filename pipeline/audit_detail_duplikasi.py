
from pathlib import Path
from collections import Counter
import csv

from pyspark.sql import SparkSession, functions as F
from pyproj import Transformer
from shapely import wkt
from shapely.ops import transform as transform_geometry


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_BRONZE = BASE_DIR / "data" / "bronze" / "osm_usaha"
INPUT_AUDIT = BASE_DIR / "data" / "audit" / "pasangan_duplikat_umkm.csv"
OUTPUT = BASE_DIR / "data" / "audit" / "detail_duplikasi_geometri.csv"

# UTM zona 48S untuk wilayah Bandung
transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32748",
    always_xy=True
)


def way_area_sama(osm_id_1, osm_id_2):
    """
    Memeriksa apakah pasangan way dan area berasal
    dari ID way OSM yang sama.

    Konvensi ID area osmium: area ID = 2 x way ID.
    """
    if not osm_id_1 or not osm_id_2:
        return False

    pasangan = [(osm_id_1, osm_id_2), (osm_id_2, osm_id_1)]

    for way_id, area_id in pasangan:
        if way_id.startswith("w") and area_id.startswith("a"):
            try:
                return int(area_id[1:]) == 2 * int(way_id[1:])
            except ValueError:
                return False

    return False


def baca_geometri(wkt_text):
    if not wkt_text:
        return None

    try:
        geom = wkt.loads(wkt_text)

        if geom.is_empty:
            return None

        if not geom.is_valid and geom.geom_type in (
            "Polygon",
            "MultiPolygon"
        ):
            geom = geom.buffer(0)

        if geom.is_empty:
            return None

        return transform_geometry(transformer.transform, geom)

    except Exception:
        return None


def hitung_metrik(g1, g2):
    """
    Menghitung jarak dan tingkat tumpang tindih geometri.
    Semua pengukuran dilakukan dalam proyeksi meter.
    """
    hasil = {
        "jarak_geometri_meter": None,
        "beririsan": False,
        "panjang_overlap_line_1": None,
        "panjang_overlap_line_2": None,
        "rasio_overlap_polygon": None
    }

    if g1 is None or g2 is None:
        return hasil

    try:
        hasil["jarak_geometri_meter"] = round(g1.distance(g2), 2)
        hasil["beririsan"] = g1.intersects(g2)

        intersection = g1.intersection(g2)

        if g1.geom_type in ("LineString", "MultiLineString"):
            if g1.length > 0:
                hasil["panjang_overlap_line_1"] = round(
                    intersection.length / g1.length, 4
                )

        if g2.geom_type in ("LineString", "MultiLineString"):
            if g2.length > 0:
                hasil["panjang_overlap_line_2"] = round(
                    intersection.length / g2.length, 4
                )

        if g1.area > 0 and g2.area > 0:
            luas_minimum = min(g1.area, g2.area)

            hasil["rasio_overlap_polygon"] = round(
                intersection.area / luas_minimum, 4
            )

    except Exception:
        pass

    return hasil


def klasifikasi(id_sama, metrik):
    if id_sama:
        return (
            "DUPLIKASI_REPRESENTASI_OSM",
            "ID way dan area menunjukkan sumber way yang sama."
        )

    jarak = metrik["jarak_geometri_meter"]
    overlap_1 = metrik["panjang_overlap_line_1"]
    overlap_2 = metrik["panjang_overlap_line_2"]
    overlap_polygon = metrik["rasio_overlap_polygon"]

    if jarak is None:
        return "WKT_TIDAK_TERSEDIA", "Geometri tidak dapat dibaca."

    if (
        (overlap_1 is not None and overlap_1 >= 0.80)
        or (overlap_2 is not None and overlap_2 >= 0.80)
        or (
            overlap_polygon is not None
            and overlap_polygon >= 0.80
        )
    ):
        return (
            "KANDIDAT_DUPLIKAT_KUAT",
            "Sebagian besar geometri saling bertumpang tindih."
        )

    if metrik["beririsan"] or jarak <= 1:
        return (
            "PERLU_PEMERIKSAAN",
            "Geometri beririsan atau sangat berdekatan."
        )

    return (
        "KEMUNGKINAN_CABANG_BERBEDA",
        "Geometri tidak beririsan dan memiliki jarak."
    )


spark = (
    SparkSession.builder
    .appName("Audit Detail Duplikasi Geometri UMKM")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    # Baca hasil audit jarak tahap pertama
    with open(INPUT_AUDIT, newline="", encoding="utf-8-sig") as file:
        pasangan = list(csv.DictReader(file))

    # Ambil seluruh osm_id unik dari pasangan
    ids = set()

    for item in pasangan:
        ids.add(item["osm_id_1"])
        ids.add(item["osm_id_2"])

    print("Jumlah pasangan yang diperiksa:", len(pasangan))
    print("Jumlah osm_id unik:", len(ids))

    # Ambil WKT dari Bronze hanya untuk ID yang diperlukan
    df = (
        spark.read.parquet(str(INPUT_BRONZE))
        .filter(F.col("osm_id").isin(*sorted(ids)))
        .select("osm_id", "geometry_wkt")
    )

    geometri = {
        row["osm_id"]: baca_geometri(row["geometry_wkt"])
        for row in df.collect()
    }

    hasil = []

    for item in pasangan:
        id_1 = item["osm_id_1"]
        id_2 = item["osm_id_2"]

        g1 = geometri.get(id_1)
        g2 = geometri.get(id_2)

        id_sama = way_area_sama(id_1, id_2)

        metrik = hitung_metrik(g1, g2)

        keputusan, alasan = klasifikasi(id_sama, metrik)

        hasil.append({
            "nama_normal": item["nama_normal"],
            "kategori_umkm": item["kategori_umkm"],
            "osm_id_1": id_1,
            "osm_id_2": id_2,
            "nama_1": item["nama_1"],
            "nama_2": item["nama_2"],
            "geometry_1": item["geometry_1"],
            "geometry_2": item["geometry_2"],
            "jarak_centroid_meter": item["jarak_meter"],
            "id_way_area_sama": id_sama,
            "jarak_geometri_meter": metrik["jarak_geometri_meter"],
            "beririsan": metrik["beririsan"],
            "panjang_overlap_line_1": metrik["panjang_overlap_line_1"],
            "panjang_overlap_line_2": metrik["panjang_overlap_line_2"],
            "rasio_overlap_polygon": metrik["rasio_overlap_polygon"],
            "keputusan_awal": keputusan,
            "alasan": alasan
        })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    kolom = list(hasil[0].keys()) if hasil else []

    with open(
        OUTPUT,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        if kolom:
            writer = csv.DictWriter(file, fieldnames=kolom)
            writer.writeheader()
            writer.writerows(hasil)

    print("\n===== HASIL AUDIT GEOMETRI =====")
    print("Total pasangan:", len(hasil))

    distribusi = Counter(
        item["keputusan_awal"] for item in hasil
    )

    for kategori, jumlah in distribusi.items():
        print(f"{kategori}: {jumlah}")

    print("\n10 PASANGAN DENGAN INDIKASI DUPLIKASI TERKUAT:")

    prioritas = [
        "DUPLIKASI_REPRESENTASI_OSM",
        "KANDIDAT_DUPLIKAT_KUAT",
        "PERLU_PEMERIKSAAN",
        "KEMUNGKINAN_CABANG_BERBEDA",
        "WKT_TIDAK_TERSEDIA"
    ]

    urutan = {
        nama: nomor for nomor, nama in enumerate(prioritas)
    }

    hasil_urut = sorted(
        hasil,
        key=lambda x: (
            urutan.get(x["keputusan_awal"], 99),
            x["jarak_geometri_meter"]
            if x["jarak_geometri_meter"] is not None
            else float("inf")
        )
    )

    for item in hasil_urut[:10]:
        print({
            "nama": item["nama_normal"],
            "osm_id_1": item["osm_id_1"],
            "osm_id_2": item["osm_id_2"],
            "id_way_area_sama": item["id_way_area_sama"],
            "jarak_geometri": item["jarak_geometri_meter"],
            "keputusan": item["keputusan_awal"]
        })

    print("\nFile hasil:", OUTPUT)

finally:
    spark.stop()
