"""#48: skor peluang multi-resolusi (H3 res 6 dan kabupaten).

Dihitung dari jumlah usaha di sel sendiri (aditif), bukan dari rata-rata
skor res 8 dan bukan dari angka cincin tetangga yang saling tumpang tindih.
    A = total usaha di wilayah / banyak sel res 8
    C = usaha sejenis di wilayah / banyak sel res 8
    S = 100 x ln(1+A) / maks ln(1+A) pada level itu / (1+C)
"""
import argparse
from pathlib import Path

import duckdb

from pipeline.gold.ke_duckdb_silver import KAPASITAS_HARIAN

KABUPATEN = "Kota Bandung"  # sama dengan prototipe res 8
TABEL = "gold_skor_peluang_ringkas"


def bangun_skor(con, silver: str) -> None:
    """Membuat/mengganti satu tabel; tabel Gold lain tidak disentuh."""
    baca = lambda nama: con.read_parquet(f"{Path(silver).as_posix()}/{nama}/*.parquet")
    baca("silver_wilayah_h3").create_view("v_wilayah")
    baca("silver_h3_usaha_agregat").create_view("v_usaha")
    con.execute("CREATE TEMP TABLE jenis (jenis_usaha VARCHAR)")
    con.executemany("INSERT INTO jenis VALUES (?)",
                    [(j,) for j in KAPASITAS_HARIAN])

    asing = con.execute("""
        SELECT count(*) FROM v_usaha u
        WHERE regexp_replace(kategori_umkm, ' HP$', '')
                NOT IN (SELECT jenis_usaha FROM jenis)
           OR h3_res8 NOT IN (SELECT h3_res8 FROM v_wilayah)
    """).fetchone()[0]
    if asing:
        raise ValueError(f"{asing} baris usaha di luar 12 jenis atau wilayah")

    con.execute(f"""
        CREATE OR REPLACE TABLE {TABEL} AS
        WITH sel AS (
            SELECT 'res6' AS level, h3_res6 AS wilayah, h3_res8 FROM v_wilayah
            UNION ALL
            SELECT 'kabupaten', '{KABUPATEN}', h3_res8 FROM v_wilayah
        ),
        area AS (
            SELECT level, wilayah, count(*) AS n_sel FROM sel GROUP BY ALL
        ),
        fakta AS (
            SELECT level, wilayah,
                   regexp_replace(kategori_umkm, ' HP$', '') AS jenis_usaha,
                   sum(jumlah_usaha)::BIGINT AS n_pesaing
            FROM sel JOIN v_usaha USING (h3_res8)
            GROUP BY ALL
        ),
        lengkap AS (
            SELECT a.level, a.wilayah, j.jenis_usaha, a.n_sel,
                   coalesce(f.n_pesaing, 0) AS n_pesaing
            FROM area a CROSS JOIN jenis j
            LEFT JOIN fakta f USING (level, wilayah, jenis_usaha)
        ),
        total AS (
            SELECT *, (sum(n_pesaing) OVER (PARTITION BY level, wilayah))::BIGINT
                      AS n_usaha_total
            FROM lengkap
        ),
        norm AS (
            SELECT *, max(ln(1 + n_usaha_total / n_sel))
                      OVER (PARTITION BY level) AS m
            FROM total
        )
        SELECT level, wilayah, jenis_usaha, n_sel, n_usaha_total, n_pesaing,
               CASE WHEN m > 0 THEN
                    100 * ln(1 + n_usaha_total / n_sel) / m
                    / (1 + n_pesaing / n_sel)
               ELSE 0 END AS skor
        FROM norm
        ORDER BY level, wilayah, jenis_usaha
    """)
    con.execute("DROP VIEW v_wilayah")
    con.execute("DROP VIEW v_usaha")
    con.execute("DROP TABLE jenis")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--silver", default="data/silver")
    p.add_argument("--duckdb", default="data/gold/gold_silver.duckdb")
    a = p.parse_args()
    if not Path(a.duckdb).exists():
        raise SystemExit(f"Database tidak ditemukan: {a.duckdb}")
    with duckdb.connect(a.duckdb) as con:
        bangun_skor(con, a.silver)
        print(con.execute(f"""
            SELECT level, count(*), sum(n_pesaing), min(skor), max(skor)
            FROM {TABEL} GROUP BY level ORDER BY level
        """).fetchall())
        print(con.execute(f"""
            SELECT jenis_usaha, round(skor, 2) FROM {TABEL}
            WHERE level = 'kabupaten' ORDER BY skor DESC LIMIT 5
        """).fetchall())


if __name__ == "__main__":
    main()
