
from pathlib import Path
from collections import Counter
import csv
import re
import unicodedata

from pyspark.sql import SparkSession, functions as F
from pyproj import Transformer
from shapely import wkt
from shapely.ops import transform as shapely_transform


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_BRONZE = BASE_DIR / "data" / "bronze" / "osm_usaha"
INPUT_AUDIT = BASE_DIR / "data" / "audit" / "detail_duplikasi_geometri.csv"

OUTPUT = BASE_DIR / "data" / "audit" / "validasi_way_area.csv"

transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32748",
    always_xy=True
)

TAG_PENTING = [
    "name",
    "amenity",
    "shop",
    "craft",
    "brand",
    "operator",
    "cuisine"
]


def normalisasi(value):
    if not value:
        return None

    value = unicodedata.normalize("NFKC", str(value))
    value = value.lower().strip()
    value = re.sub(r"\s+", " ", value)

    return value or None


def way_area_sama(id1, id2):
    for way_id, area_id in [(id1, id2), (id2, id1)]:
        if way_id.startswith("w") and area_id.startswith("a"):
            try:
                return int(area_id[1:]) == 2 * int(way_id[1:])
            except ValueError:
                return False

    return False


def parse_geometry(wkt_text):
    if not wkt_text:
        return None

    try:
        geom = wkt.loads(wkt_text)

        if geom.is_empty:
            return None

        if not geom.is_valid:
            geom = geom.buffer(0)

        if geom.is_empty:
            return None

        return shapely_transform(
            transformer.transform,
            geom
        )

    except Exception:
        return None


def periksa_tag(tag1, tag2):
    konflik = []
    cocok = []

    for key in TAG_PENTING:
        value1 = normalisasi(tag1.get(key))
        value2 = normalisasi(tag2.get(key))

        if value1 and value2:
            if value1 == value2:
                cocok.append(key)
            else:
                konflik.append(
                    f"{key}: {value1} != {value2}"
                )

    return cocok, konflik


def periksa_geometri(g1, g2):
    hasil = {
        "jarak_geometri_meter": None,
        "rasio_overlap_boundary": None,
        "geometri_konsisten": False
    }

    if g1 is None or g2 is None:
        return hasil

    try:
        jarak = g1.distance(g2)

        hasil["jarak_geometri_meter"] = round(jarak, 3)

        line = None
        polygon = None

        if g1.geom_type in ("LineString", "MultiLineString"):
            line = g1

        if g2.geom_type in ("LineString", "MultiLineString"):
            line = g2

        if g1.geom_type in ("Polygon", "MultiPolygon"):
            polygon = g1

        if g2.geom_type in ("Polygon", "MultiPolygon"):
            polygon = g2

        if line is not None and polygon is not None:
            if line.length > 0:
                overlap = line.intersection(
                    polygon.boundary
                ).length / line.length

                hasil["rasio_overlap_boundary"] = round(
                    overlap, 4
                )

                hasil["geometri_konsisten"] = (
                    jarak <= 0.5 and overlap >= 0.80
                )

        elif jarak <= 0.5:
            hasil["geometri_konsisten"] = True

    except Exception:
        pass

    return hasil


spark = (
    SparkSession.builder
    .appName("Validasi Duplikasi Way Area")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    # 1. Baca pasangan yang sebelumnya terindikasi duplikasi.
    with open(
        INPUT_AUDIT,
        newline="",
        encoding="utf-8-sig"
    ) as file:
        semua_pasangan = list(csv.DictReader(file))

    pasangan = [
        item for item in semua_pasangan
        if item["keputusan_awal"] == "DUPLIKASI_REPRESENTASI_OSM"
    ]

    print("Pasangan yang divalidasi:", len(pasangan))

    ids = set()

    for item in pasangan:
        ids.add(item["osm_id_1"])
        ids.add(item["osm_id_2"])

    # 2. Ambil tag dan WKT dari Bronze.
    df = (
        spark.read.parquet(str(INPUT_BRONZE))
        .filter(F.col("osm_id").isin(*sorted(ids)))
        .select("osm_id", "tag", "geometry_wkt")
    )

    objek = {}

    for row in df.collect():
        objek[row["osm_id"]] = {
            "tag": dict(row["tag"]) if row["tag"] else {},
            "geometry": parse_geometry(row["geometry_wkt"])
        }

    # 3. Validasi setiap pasangan.
    hasil = []

    for item in pasangan:
        id1 = item["osm_id_1"]
        id2 = item["osm_id_2"]

        obj1 = objek.get(id1)
        obj2 = objek.get(id2)

        if obj1 is None or obj2 is None:
            hasil.append({
                **item,
                "id_way_area_valid": way_area_sama(id1, id2),
                "tag_cocok": "",
                "konflik_tag": "Objek tidak ditemukan di Bronze",
                "jarak_geometri_meter": None,
                "rasio_overlap_boundary": None,
                "geometri_konsisten": False,
                "status_validasi": "PERLU_PEMERIKSAAN"
            })
            continue

        tag1 = obj1["tag"]
        tag2 = obj2["tag"]

        cocok, konflik = periksa_tag(tag1, tag2)

        metrik = periksa_geometri(
            obj1["geometry"],
            obj2["geometry"]
        )

        id_valid = way_area_sama(id1, id2)

        # Konflik nilai tag penting harus diperiksa manual.
        if konflik:
            status = "KONFLIK_TAG"

        elif id_valid and metrik["geometri_konsisten"]:
            status = "DUPLIKASI_TERVERIFIKASI"

        else:
            status = "PERLU_PEMERIKSAAN"

        hasil.append({
            **item,
            "id_way_area_valid": id_valid,
            "tag_cocok": ",".join(cocok),
            "konflik_tag": "; ".join(konflik),
            "jarak_geometri_meter": metrik[
                "jarak_geometri_meter"
            ],
            "rasio_overlap_boundary": metrik[
                "rasio_overlap_boundary"
            ],
            "geometri_konsisten": metrik[
                "geometri_konsisten"
            ],
            "status_validasi": status
        })

    # 4. Simpan hasil.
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

    # 5. Ringkasan.
    distribusi = Counter(
        item["status_validasi"] for item in hasil
    )

    semua_id = set()

    for item in hasil:
        semua_id.add(item["osm_id_1"])
        semua_id.add(item["osm_id_2"])

    print("\n===== HASIL VALIDASI WAY-AREA =====")
    print("Total pasangan:", len(hasil))
    print("Objek unik yang terlibat:", len(semua_id))

    for status, jumlah in distribusi.items():
        print(f"{status}: {jumlah}")

    print("\n10 HASIL VALIDASI PERTAMA:")

    for item in hasil[:10]:
        print({
            "nama": item["nama_normal"],
            "osm_id_1": item["osm_id_1"],
            "osm_id_2": item["osm_id_2"],
            "tag_cocok": item["tag_cocok"],
            "konflik_tag": item["konflik_tag"],
            "overlap_boundary": item["rasio_overlap_boundary"],
            "status": item["status_validasi"]
        })

    print("\nFile hasil:", OUTPUT)

finally:
    spark.stop()
