"""Adapter data aplikasi TitikRintis."""

from pathlib import Path
import streamlit as st

try:
    import duckdb
except ModuleNotFoundError:
    duckdb = None


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "dist" / "gold_p3_keuangan.duckdb"
LEGACY_DB_PATH = BASE_DIR / "dist" / "gold_silver.duckdb"


def get_db_path():
    if not DB_PATH.is_file():
        if DB_PATH.name == "gold_p3_keuangan.duckdb" and LEGACY_DB_PATH.is_file():
            return LEGACY_DB_PATH
        raise FileNotFoundError(
            f"Database tidak ditemukan: {DB_PATH}"
        )

    return DB_PATH


def get_connection():
    if duckdb is None:
        raise RuntimeError(
            "Library DuckDB belum terpasang. Jalankan: python -m pip install duckdb"
        )
    return duckdb.connect(
        str(get_db_path()),
        read_only=True
    )


def get_application_status():
    try:
        with get_connection() as conn:
            tables = conn.execute("SHOW TABLES").fetchall()

        return f"Database Gold terhubung: {get_db_path().name}. {len(tables)} tabel tersedia."

    except Exception as e:
        return f"Koneksi database gagal: {e}"

def get_data_version():
    db_path = get_db_path()

    with get_connection() as conn:
        tables = conn.execute("SHOW TABLES").fetchall()

        if ("gold_metadata",) in tables:
            version = conn.execute(
                "SELECT MAX(loaded_at) FROM gold_metadata"
            ).fetchone()[0]

            if version is not None:
                return f"{db_path}:{version}:{db_path.stat().st_mtime_ns}"

    return f"{db_path}:{db_path.stat().st_mtime_ns}"

@st.cache_data(show_spinner=False)
def _cached_query(db_path, version, sql, params):
    if duckdb is None:
        raise RuntimeError(
            "Library DuckDB belum terpasang. Jalankan: python -m pip install duckdb"
        )
    with duckdb.connect(db_path, read_only=True) as conn:
        return conn.execute(sql, params).df()


def query_data(sql, params=None):
    return _cached_query(
        str(get_db_path()),
        get_data_version(),
        sql,
        tuple(params or [])
    )

def get_h3_cells(wilayah=None):
    sql = "SELECT * FROM gold_sel_h3"
    params = []

    if wilayah:
        sql += " WHERE kabupaten = ?"
        params.append(wilayah)

    return query_data(sql, params)

def get_wilayah():
    sql = """
        SELECT DISTINCT kabupaten
        FROM gold_sel_h3
        WHERE kabupaten IS NOT NULL
        ORDER BY kabupaten
    """

    return query_data(sql)["kabupaten"].tolist()

def rekomendasi(modal, minat, wilayah):
    sql = """
        SELECT *
        FROM gold_rekomendasi
        WHERE modal_awal <= ?
        AND LOWER(TRIM(kategori_minat)) = ?
        AND kabupaten = ?
        ORDER BY skor DESC NULLS LAST,
                 CASE WHEN skor IS NULL THEN modal_awal END ASC,
                 h3_8 ASC,
                 jenis_usaha ASC
        LIMIT 5
    """

    params = [
        modal,
        minat.strip().lower(),
        wilayah
    ]

    return query_data(sql, params)


def get_wizard_options():
    """Ambil pasangan wilayah dan kategori yang tersedia di tabel kandidat."""
    return query_data("""
        SELECT DISTINCT kabupaten, LOWER(TRIM(kategori_minat)) AS kategori_minat
        FROM gold_rekomendasi
        WHERE TRIM(kabupaten) <> '' AND TRIM(kategori_minat) <> ''
        ORDER BY kabupaten, kategori_minat
    """)


def get_finance_candidates():
    return query_data("""
        SELECT jenis_usaha, kabupaten, kecamatan, h3_8, skor,
               modal_awal, biaya_tetap, harga, biaya_var, q_realistis
        FROM gold_rekomendasi
        WHERE modal_awal IS NOT NULL AND biaya_tetap IS NOT NULL
          AND harga IS NOT NULL AND biaya_var IS NOT NULL AND q_realistis IS NOT NULL
        ORDER BY jenis_usaha, skor DESC NULLS LAST, h3_8
    """)


def get_sensitivity(jenis_usaha, kabupaten):
    """Sensitivitas Gold untuk baseline median kandidat per jenis/wilayah."""
    with get_connection() as conn:
        if ("gold_sensitivitas",) not in conn.execute("SHOW TABLES").fetchall():
            return None
    return query_data("""
        SELECT variabel, perubahan_persen, laba_baseline, laba_realistis,
               balik_modal_baseline, balik_modal_realistis, delta_laba,
               q_baseline, q_skenario, bep_unit, catatan
        FROM gold_sensitivitas
        WHERE jenis_usaha = ? AND kabupaten = ?
        ORDER BY variabel, perubahan_persen
    """, [jenis_usaha, kabupaten])
