
from pathlib import Path
from collections import Counter, defaultdict
import csv
import sys
import traceback

from pyspark.sql import SparkSession, functions as F
from shapely import wkt, make_valid
from shapely.ops import transform
from pyproj import Transformer


# ============================================================
# KONFIGURASI
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    BASE_DIR
    / "data/bronze/full/osm_batas_cluster_w4_final"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data/audit/full/hierarki_administrasi"
)

OUTPUT_CSV = OUTPUT_DIR / "hierarki_admin_full.csv"
REVIEW_CSV = OUTPUT_DIR / "hierarki_admin_perlu_review.csv"
PARQUET_DIR = OUTPUT_DIR / "hierarki_admin_full_parquet"

TARGET_PROVINCES = {
    "Jawa Barat",
    "Jawa Tengah",
    "Daerah Khusus Ibukota Jakarta",
}

DISPLAY_NAMES = {
    "Jawa Barat": "Jawa Barat",
    "Jawa Tengah": "Jawa Tengah",
    "Daerah Khusus Ibukota Jakarta": "DKI Jakarta",
}

THRESHOLD_VALID = 99.0

SOURCE_CRS = "EPSG:4326"
TARGET_CRS = "EPSG:6933"


# ============================================================
# FUNGSI BANTUAN
# ============================================================

def clean_name(value):
    if value is None:
        return None

    value = str(value).strip()
    return value if value else None


def load_level(df, level, transformer):
    """
    Membaca boundary administrative MultiPolygon
    berdasarkan admin_level.
    """

    rows = (
        df.filter(
            (F.element_at("tag", "boundary") == "administrative")
            & (F.element_at("tag", "admin_level") == str(level))
            & (F.col("geometry_type") == "MultiPolygon")
        )
        .select(
            "osm_id",
            F.coalesce(
                F.element_at("tag", "name"),
                F.col("nama"),
            ).alias("nama"),
            "geometry_wkt",
        )
        .collect()
    )

    result = []
    gagal = 0

    for row in rows:
        try:
            if not row["geometry_wkt"]:
                gagal += 1
                continue

            geom = make_valid(wkt.loads(row["geometry_wkt"]))
            geom = transform(transformer.transform, geom)

            if geom.is_empty or geom.area <= 0:
                gagal += 1
                continue

            result.append({
                "osm_id": row["osm_id"],
                "nama": clean_name(row["nama"]),
                "geom": geom,
            })

        except Exception:
            gagal += 1

    print(
        f"Level {level}: {len(result)} berhasil, "
        f"{gagal} gagal dibaca"
    )

    return result


def match_children(children, parents):
    """
    Memilih induk dengan persentase irisan terbesar.

    Rasio dihitung terhadap luas poligon anak.

    Jika tidak ada irisan positif, parent = None.
    """

    results = []

    for child in children:
        candidates = []

        for parent in parents:
            try:
                intersection_area = (
                    child["geom"].intersection(parent["geom"]).area
                )

                ratio = (
                    intersection_area / child["geom"].area * 100
                )

                if ratio > 0:
                    candidates.append((ratio, parent))

            except Exception:
                continue

        candidates.sort(
            key=lambda item: (
                -item[0],
                str(item[1]["osm_id"]),
            )
        )

        if not candidates:
            results.append({
                "child": child,
                "parent": None,
                "ratio": 0.0,
                "status": "TIDAK_COCOK",
            })
            continue

        ratio, parent = candidates[0]

        status = (
            "VALID"
            if ratio >= THRESHOLD_VALID
            else "PERLU_REVIEW"
        )

        results.append({
            "child": child,
            "parent": parent,
            "ratio": ratio,
            "status": status,
        })

    return results


def write_csv(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=columns,
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# MAIN
# ============================================================

def main():

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Input Bronze tidak ditemukan: {INPUT_PATH}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if OUTPUT_CSV.exists() or REVIEW_CSV.exists() or PARQUET_DIR.exists():
        raise FileExistsError(
            "Output audit sudah ada. "
            "Pindahkan atau arsipkan output sebelumnya "
            "sebelum menjalankan ulang."
        )

    spark = (
        SparkSession.builder
        .appName("Audit Hierarki Administrasi Full")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        print("=" * 75)
        print("AUDIT HIERARKI ADMINISTRASI FULL")
        print("=" * 75)

        transformer = Transformer.from_crs(
            SOURCE_CRS,
            TARGET_CRS,
            always_xy=True,
        )

        df = spark.read.parquet(str(INPUT_PATH))

        levels = {}

        for level in (4, 5, 6, 7):
            levels[level] = load_level(
                df,
                level,
                transformer,
            )

        l4 = levels[4]
        l5 = levels[5]
        l6 = levels[6]
        l7 = levels[7]

        print("\nJumlah poligon:")
        for level in (4, 5, 6, 7):
            print(f"Level {level}: {len(levels[level])}")

        # ----------------------------------------------------
        # LEVEL 5 -> LEVEL 4
        # ----------------------------------------------------

        print("\nMemetakan kabupaten/kota ke provinsi...")
        match5 = match_children(l5, l4)

        parent5 = {
            item["child"]["osm_id"]: item
            for item in match5
        }

        # ----------------------------------------------------
        # LEVEL 6 -> LEVEL 5
        # ----------------------------------------------------

        print("Memetakan kecamatan ke kabupaten/kota...")
        match6 = match_children(l6, l5)

        parent6 = {
            item["child"]["osm_id"]: item
            for item in match6
        }

        # ----------------------------------------------------
        # LEVEL 7 -> LEVEL 6
        # ----------------------------------------------------

        print("Memetakan desa/kelurahan ke kecamatan...")
        match7 = match_children(l7, l6)

        # ----------------------------------------------------
        # MEMBANGUN RANTAI LENGKAP
        # ----------------------------------------------------

        hierarchy_rows = []
        review_rows = []
        unmatched_rows = []

        counter = Counter()
        province_counter = defaultdict(Counter)

        for item7 in match7:

            desa = item7["child"]
            kec = item7["parent"]

            base = {
                "osm_id_provinsi": None,
                "nama_provinsi": None,
                "osm_id_kabkota": None,
                "nama_kabkota": None,
                "osm_id_kecamatan": None,
                "nama_kecamatan": None,
                "osm_id_desa_kelurahan": desa["osm_id"],
                "nama_desa_kelurahan": desa["nama"],
                "rasio_desa_ke_kecamatan": item7["ratio"],
                "rasio_kecamatan_ke_kabkota": 0.0,
                "rasio_kabkota_ke_provinsi": 0.0,
                "status_validasi": None,
                "keterangan": None,
            }

            # Tidak menemukan kecamatan induk.
            if kec is None:
                base["status_validasi"] = "TIDAK_COCOK"
                base["keterangan"] = "Tidak ada irisan positif level 7 ke 6"

                hierarchy_rows.append(base)
                unmatched_rows.append(base.copy())
                counter["LEVEL7_TIDAK_COCOK"] += 1
                continue

            base["osm_id_kecamatan"] = kec["osm_id"]
            base["nama_kecamatan"] = kec["nama"]

            # Cari kabupaten/kota induk kecamatan.
            item6 = parent6.get(kec["osm_id"])

            if not item6 or item6["parent"] is None:
                base["status_validasi"] = "TIDAK_COCOK"
                base["keterangan"] = "Tidak ada induk level 5"

                hierarchy_rows.append(base)
                unmatched_rows.append(base.copy())
                counter["LEVEL6_TIDAK_COCOK"] += 1
                continue

            kab = item6["parent"]

            base["osm_id_kabkota"] = kab["osm_id"]
            base["nama_kabkota"] = kab["nama"]
            base["rasio_kecamatan_ke_kabkota"] = item6["ratio"]

            # Cari provinsi induk kabupaten/kota.
            item5 = parent5.get(kab["osm_id"])

            if not item5 or item5["parent"] is None:
                base["status_validasi"] = "TIDAK_COCOK"
                base["keterangan"] = "Tidak ada induk level 4"

                hierarchy_rows.append(base)
                unmatched_rows.append(base.copy())
                counter["LEVEL5_TIDAK_COCOK"] += 1
                continue

            prov = item5["parent"]

            base["osm_id_provinsi"] = prov["osm_id"]
            base["nama_provinsi"] = prov["nama"]
            base["rasio_kabkota_ke_provinsi"] = item5["ratio"]

            # Di luar cakupan proyek.
            if prov["nama"] not in TARGET_PROVINCES:
                counter["DI_LUAR_TARGET"] += 1
                continue

            ratios = [
                item7["ratio"],
                item6["ratio"],
                item5["ratio"],
            ]

            if all(r >= THRESHOLD_VALID for r in ratios):
                status = "VALID"
            else:
                status = "PERLU_REVIEW"

            base["status_validasi"] = status

            if status == "PERLU_REVIEW":
                base["keterangan"] = (
                    "Minimal satu hubungan memiliki rasio irisan "
                    "di bawah ambang validasi"
                )
                review_rows.append(base.copy())

            hierarchy_rows.append(base)

            counter[status] += 1

            display_province = DISPLAY_NAMES.get(
                prov["nama"],
                prov["nama"],
            )

            province_counter[display_province][status] += 1
            province_counter[display_province]["TOTAL"] += 1

        # ----------------------------------------------------
        # MENAMBAHKAN HASIL TIDAK COCOK LEVEL 7
        # ----------------------------------------------------

        # Semua desa/kelurahan yang gagal tetap masuk audit.
        # Objek gagal tidak dihilangkan dari catatan.

        # ----------------------------------------------------
        # RINGKASAN
        # ----------------------------------------------------

        print("\n" + "=" * 75)
        print("RINGKASAN RANTAI ADMINISTRASI TARGET")
        print("=" * 75)

        print(f"Level 7 terbaca          : {len(l7)}")
        print(f"Rantai VALID             : {counter['VALID']}")
        print(f"PERLU_REVIEW             : {counter['PERLU_REVIEW']}")
        print(f"Di luar target           : {counter['DI_LUAR_TARGET']}")
        print(f"Gagal level 7 -> 6       : {counter['LEVEL7_TIDAK_COCOK']}")
        print(f"Gagal level 6 -> 5       : {counter['LEVEL6_TIDAK_COCOK']}")
        print(f"Gagal level 5 -> 4       : {counter['LEVEL5_TIDAK_COCOK']}")

        print("\n" + "=" * 75)
        print("RINGKASAN PER PROVINSI")
        print("=" * 75)

        for province in (
            "DKI Jakarta",
            "Jawa Barat",
            "Jawa Tengah",
        ):
            stats = province_counter[province]

            print(
                f"{province:20} "
                f"total={stats['TOTAL']:5} "
                f"valid={stats['VALID']:5} "
                f"review={stats['PERLU_REVIEW']:5}"
            )

        # ----------------------------------------------------
        # CONTOH REVIEW
        # ----------------------------------------------------

        print("\n" + "=" * 75)
        print("CONTOH PERLU REVIEW")
        print("=" * 75)

        review_sorted = sorted(
            review_rows,
            key=lambda row: min(
                row["rasio_desa_ke_kecamatan"],
                row["rasio_kecamatan_ke_kabkota"],
                row["rasio_kabkota_ke_provinsi"],
            ),
        )

        for row in review_sorted[:40]:
            print(
                f"{row['nama_desa_kelurahan']} -> "
                f"{row['nama_kecamatan']} -> "
                f"{row['nama_kabkota']} -> "
                f"{row['nama_provinsi']} | "
                f"{row['rasio_desa_ke_kecamatan']:.4f}% / "
                f"{row['rasio_kecamatan_ke_kabkota']:.4f}% / "
                f"{row['rasio_kabkota_ke_provinsi']:.4f}%"
            )

        # ----------------------------------------------------
        # SIMPAN HASIL
        # ----------------------------------------------------

        columns = [
            "osm_id_provinsi",
            "nama_provinsi",
            "osm_id_kabkota",
            "nama_kabkota",
            "osm_id_kecamatan",
            "nama_kecamatan",
            "osm_id_desa_kelurahan",
            "nama_desa_kelurahan",
            "rasio_desa_ke_kecamatan",
            "rasio_kecamatan_ke_kabkota",
            "rasio_kabkota_ke_provinsi",
            "status_validasi",
            "keterangan",
        ]

        write_csv(
            OUTPUT_CSV,
            hierarchy_rows,
            columns,
        )

        write_csv(
            REVIEW_CSV,
            review_rows,
            columns,
        )

        # Parquet hanya berisi rantai target yang memiliki
        # induk lengkap, termasuk PERLU_REVIEW.
        spark.createDataFrame(
            hierarchy_rows,
        ).write.mode("errorifexists").parquet(
            str(PARQUET_DIR)
        )

        print("\n" + "=" * 75)
        print("OUTPUT BERHASIL DIBUAT")
        print("=" * 75)

        print(f"CSV hierarki : {OUTPUT_CSV}")
        print(f"CSV review   : {REVIEW_CSV}")
        print(f"Parquet      : {PARQUET_DIR}")

        print("\nCatatan:")
        print("- Data Bronze tidak diubah.")
        print("- Hanya tiga provinsi target masuk CSV hierarki.")
        print("- Data yang tidak cocok tetap dicatat dalam CSV hierarki.")
        print("- Hasil PERLU_REVIEW tidak dianggap VALID.")

    finally:
        spark.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nAUDIT GAGAL:", str(exc), file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
