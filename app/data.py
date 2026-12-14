"""Adapter data aplikasi.

Pada Progres 2, modul ini akan membaca gold.duckdb secara read-only atau
PostgreSQL untuk Mode Server. Halaman Streamlit harus memakai fungsi dari
modul ini, bukan membaca Bronze atau Silver secara langsung.
"""


def get_application_status() -> str:
    """Mengembalikan status sementara untuk kerangka Progres 1."""
    return "Kerangka aplikasi tersedia. Koneksi data Gold akan dibuat pada Progres 2."
