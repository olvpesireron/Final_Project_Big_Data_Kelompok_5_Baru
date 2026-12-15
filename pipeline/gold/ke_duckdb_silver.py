"""Generate Gold DuckDB using Silver OSM data."""
import argparse
from pathlib import Path
import duckdb


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", required=True)
    parser.add_argument("--silver", default="data/silver")
    parser.add_argument(
        "--output", default="data/gold/gold_silver.duckdb"
    )
    args = parser.parse_args()

    import shutil

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    if output.exists():
        raise FileExistsError(output)

    shutil.copyfile(args.demo, output)

    with duckdb.connect(str(output)) as db:
        for name in [
            "silver_h3_usaha_agregat",
            "silver_h3_res6_usaha_agregat",
            "silver_wilayah_h3",
        ]:
            files = str(
                Path(args.silver) / name / "*.parquet"
            )
            db.read_parquet(files).create_view(name)

        db.execute("""
            CREATE TEMP TABLE biaya AS
            SELECT DISTINCT
                jenis_usaha, kategori_minat,
                modal_awal, biaya_tetap,
                harga, biaya_var, bep_unit
            FROM gold_rekomendasi
        """)

        db.execute("""
            CREATE TEMP TABLE pesaing AS
            SELECT h3_res8, h3_res6,
                regexp_replace(
                    kategori_umkm, ' HP$', ''
                ) AS jenis_usaha,
                SUM(jumlah_usaha)::BIGINT AS jumlah
            FROM silver_h3_usaha_agregat
            GROUP BY 1, 2, 3
        """)

        assert db.execute(
            "SELECT COUNT(*) FROM biaya"
        ).fetchone()[0] == 12

        assert db.execute("""
            SELECT COUNT(*) FROM (
                SELECT DISTINCT jenis_usaha FROM pesaing
                EXCEPT
                SELECT jenis_usaha FROM biaya
            )
        """).fetchone()[0] == 0, "Kategori tidak cocok"

        assert db.execute("""
            SELECT COUNT(*) FROM (
                SELECT DISTINCT h3_res8 FROM pesaing
                EXCEPT
                SELECT h3_res8 FROM silver_wilayah_h3
            )
        """).fetchone()[0] == 0, "H3 wilayah tidak cocok"

        assert db.execute("""
            SELECT COUNT(*) = COUNT(DISTINCT h3_res8)
            FROM silver_wilayah_h3
        """).fetchone()[0]

        db.execute("DELETE FROM demo_info")
        db.execute("""
            INSERT INTO demo_info VALUES (
                true,
                'OSM Silver; biaya demo; bangunan dan POS belum tersedia'
            )
        """)

        db.execute("DELETE FROM gold_sel_h3")
        db.execute("""
            INSERT INTO gold_sel_h3
            SELECT h3_res8, h3_res6, lat, lon,
                'Jawa Barat', 'Kota Bandung',
                nama_kecamatan,
                NULL, NULL, NULL
            FROM silver_wilayah_h3
        """)

        db.execute("DELETE FROM gold_rekomendasi")
        db.execute("""
            INSERT INTO gold_rekomendasi
            SELECT
                s.h3_8, s.h3_6,
                s.kecamatan, s.kabupaten,
                b.jenis_usaha, b.kategori_minat,
                NULL,
                COALESCE(p.jumlah, 0),
                NULL,
                b.modal_awal, b.biaya_tetap,
                b.harga, b.biaya_var,
                NULL, b.bep_unit,
                NULL, NULL, NULL,
                NULL, NULL, NULL
            FROM gold_sel_h3 s
            CROSS JOIN biaya b
            LEFT JOIN pesaing p
                ON s.h3_8 = p.h3_res8
                AND b.jenis_usaha = p.jenis_usaha
        """)

        db.execute("DELETE FROM gold_cube_peluang")
        db.execute("""
            INSERT INTO gold_cube_peluang
            SELECT jenis_usaha, kabupaten,
                NULL AS bulan,
                (
                    grouping_id(jenis_usaha, kabupaten)
                    * 2 + 1
                )::INTEGER AS gid,
                SUM(n_pesaing_sekitar)::BIGINT,
                NULL, NULL, NULL, NULL
            FROM gold_rekomendasi
            GROUP BY CUBE(jenis_usaha, kabupaten)
        """)

        db.execute("DELETE FROM gold_rollup_wilayah")
        db.execute("""
            INSERT INTO gold_rollup_wilayah
            SELECT
                s.provinsi, s.kabupaten, s.kecamatan,
                r.jenis_usaha,
                grouping_id(
                    s.provinsi, s.kabupaten, s.kecamatan
                )::INTEGER,
                SUM(r.n_pesaing_sekitar)::BIGINT,
                NULL, NULL, NULL, NULL
            FROM gold_rekomendasi r
            JOIN gold_sel_h3 s USING(h3_8)
            GROUP BY GROUPING SETS (
                (r.jenis_usaha, s.provinsi,
                 s.kabupaten, s.kecamatan),
                (r.jenis_usaha, s.provinsi, s.kabupaten),
                (r.jenis_usaha, s.provinsi),
                (r.jenis_usaha),
                (s.provinsi, s.kabupaten, s.kecamatan),
                (s.provinsi, s.kabupaten),
                (s.provinsi),
                ()
            )
        """)

        for name in [
            "silver_h3_usaha_agregat",
            "silver_h3_res6_usaha_agregat",
            "silver_wilayah_h3",
        ]:
            db.execute(f"DROP VIEW {name}")

    with duckdb.connect(str(output), read_only=True) as db:
        cells = db.execute(
            "SELECT COUNT(*) FROM gold_sel_h3"
        ).fetchone()[0]

        rows, total = db.execute("""
            SELECT COUNT(*), SUM(n_pesaing_sekitar)
            FROM gold_rekomendasi
        """).fetchone()

        cube = db.execute("""
            SELECT n_pesaing FROM gold_cube_peluang
            WHERE gid = 7
        """).fetchone()[0]

        rollup = db.execute("""
            SELECT n_pesaing FROM gold_rollup_wilayah
            WHERE gid = 7 AND jenis_usaha IS NULL
        """).fetchone()[0]

        assert rows == cells * 12
        assert total == cube == rollup
        assert cells == 184
        assert total == 3127

        print("TOTAL H3:", cells)
        print("TOTAL REKOMENDASI:", rows)
        print("TOTAL USAHA:", total)
        print("CUBE TOTAL:", cube)
        print("ROLLUP TOTAL:", rollup)
        print("SILVER GOLD VALIDATION SUCCESS")


if __name__ == "__main__":
    main()
