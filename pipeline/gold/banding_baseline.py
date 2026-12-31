"""#67: bandingkan skor ringkas (metode) dengan hitung dari titik (baseline).

Metode   : baca tabel gold_skor_peluang_ringkas yang sudah dihitung.
Baseline : hitung rumus yang sama dari data titik setiap kali ditanya.
Tambahan : urutan "paling ramai" (hanya jumlah usaha) sebagai contoh hasil.
"""
import argparse
import tempfile
import time
from pathlib import Path

import duckdb

from pipeline.gold.ke_duckdb_silver import KAPASITAS_HARIAN
from pipeline.gold.skor_ringkas import TABEL

ULANG = 3

SQL_METODE = f"""
    SELECT wilayah, skor FROM {TABEL}
    WHERE level = 'res6' AND jenis_usaha = ?
    ORDER BY skor DESC, wilayah LIMIT 5
"""

SQL_TITIK = """
    WITH area AS (
        SELECT h3_res6 AS wilayah, count(*) AS n_sel
        FROM read_parquet('{wilayah}') GROUP BY 1
    ),
    hitung AS (
        SELECT w.h3_res6 AS wilayah, count(*) AS total,
               count(*) FILTER (
                   regexp_replace(t.kategori_umkm, ' HP$', '') = ?) AS pesaing
        FROM read_parquet('{titik}') t
        JOIN read_parquet('{wilayah}') w USING (h3_res8)
        GROUP BY 1
    ),
    gabung AS (
        SELECT a.wilayah, a.n_sel, coalesce(h.total, 0) AS total,
               coalesce(h.pesaing, 0) AS pesaing
        FROM area a LEFT JOIN hitung h USING (wilayah)
    )
    SELECT wilayah,
           100 * ln(1 + total / n_sel) / max(ln(1 + total / n_sel)) OVER ()
           / (1 + pesaing / n_sel) AS skor
    FROM gabung ORDER BY skor DESC, wilayah LIMIT 5
"""


def ukur(fungsi):
    """Rata-rata milidetik dari ULANG kali menjawab 12 jenis usaha."""
    waktu, hasil = [], None
    for _ in range(ULANG):
        mulai = time.perf_counter()
        hasil = {j: fungsi(j) for j in KAPASITAS_HARIAN}
        waktu.append((time.perf_counter() - mulai) * 1000)
    return sum(waktu) / ULANG, waktu, hasil


def banding(db: str, silver: str, contoh: str = "Kedai kopi") -> dict:
    silver = Path(silver)
    titik = silver / "silver_osm_usaha_h3"
    wilayah = silver / "silver_wilayah_h3"
    for folder in (titik, wilayah):
        if not list(folder.glob("*.parquet")):
            raise FileNotFoundError(f"Tidak ada Parquet di {folder}")
    sql = SQL_TITIK.format(titik=f"{titik.as_posix()}/*.parquet",
                           wilayah=f"{wilayah.as_posix()}/*.parquet")

    with duckdb.connect(db, read_only=True) as con:
        t_metode, r_metode, metode = ukur(
            lambda j: con.execute(SQL_METODE, [j]).fetchall())
        ramai = con.execute(f"""
            SELECT wilayah FROM {TABEL}
            WHERE level = 'res6' AND jenis_usaha = ?
            ORDER BY n_usaha_total / n_sel DESC, wilayah LIMIT 5
        """, [contoh]).fetchall()
        rinci = {w: (s, a, c) for w, s, a, c in con.execute(f"""
            SELECT wilayah, skor, n_usaha_total / n_sel, n_pesaing / n_sel
            FROM {TABEL} WHERE level = 'res6' AND jenis_usaha = ?
        """, [contoh]).fetchall()}

    # ukuran tabel skor bila disimpan sebagai Parquet
    with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
        file = Path(tmp) / "skor.parquet"
        con.execute(f"ATTACH '{Path(db).as_posix()}' AS g (READ_ONLY)")
        con.execute(f"COPY g.{TABEL} TO '{file.as_posix()}'")
        b_metode = file.stat().st_size

    with duckdb.connect() as con:
        t_titik, r_titik, dari_titik = ukur(
            lambda j: con.execute(sql, [j]).fetchall())

    for jenis, teratas in metode.items():
        a = [(w, round(s, 6)) for w, s in teratas]
        b = [(w, round(s, 6)) for w, s in dari_titik[jenis]]
        if a != b:
            raise ValueError(f"Hasil berbeda untuk {jenis}: {a} != {b}")

    b_titik = sum(f.stat().st_size for d in (titik, wilayah)
                  for f in d.glob("*.parquet"))
    return {"t_metode": t_metode, "r_metode": r_metode, "t_titik": t_titik,
            "r_titik": r_titik, "b_metode": b_metode, "b_titik": b_titik,
            "contoh": contoh, "rinci": rinci,
            "top_metode": [w for w, _ in metode[contoh]],
            "top_ramai": [w for (w,) in ramai]}


def laporan(h: dict) -> str:
    angka = lambda xs: "; ".join(f"{x:.2f}" for x in xs)
    baris = [
        "# Perbandingan metode dengan baseline, Issue #67", "",
        "- Metode: membaca tabel skor yang sudah dihitung (res6).",
        "- Baseline: menghitung rumus yang sama dari data titik saat ditanya.",
        f"- Tugas: 5 wilayah teratas untuk 12 jenis usaha, diulang {ULANG} kali.",
        "- Hasil kedua cara sudah diperiksa sama.", "",
        "| Ukuran | Metode | Baseline |", "|---|---|---|",
        f"| Waktu rata-rata (ms) | {h['t_metode']:.2f} | {h['t_titik']:.2f} |",
        f"| Tiap ulangan (ms) | {angka(h['r_metode'])} | {angka(h['r_titik'])} |",
        f"| Ukuran data (byte) | {h['b_metode']} | {h['b_titik']} |", "",
        f"## Contoh: {h['contoh']}",
        "Urutan metode dibanding urutan sederhana (paling ramai saja).", "",
        "| Peringkat | Cara | Wilayah res6 | Skor | Usaha per sel "
        "| Pesaing per sel |", "|---|---|---|---|---|---|",
    ]
    for nama, daftar in (("Metode", h["top_metode"]), ("Ramai", h["top_ramai"])):
        for i, w in enumerate(daftar, 1):
            s, a, c = h["rinci"][w]
            baris.append(f"| {i} | {nama} | {w} | {s:.2f} | {a:.2f} | {c:.2f} |")
    baris += [
        "", "## Keterbatasan",
        "- Data kecil (satu kota) dan diukur di satu laptop.",
        "- Waktu metode belum termasuk membuat tabel, yang dilakukan sekali.",
        "- Metode memang mengurangi skor bila pesaing banyak, jadi urutan yang "
        "berbeda dari baseline bukan bukti lebih tepat.",
        "- Ketepatan terhadap omzet nyata belum diuji.", "",
    ]
    return "\n".join(baris)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duckdb", default="data/gold/gold_silver.duckdb")
    p.add_argument("--silver", default="data/silver")
    p.add_argument("--output", default="docs/perbandingan_baseline.md")
    a = p.parse_args()
    if not Path(a.duckdb).exists():
        raise SystemExit(f"Database tidak ditemukan: {a.duckdb}")
    teks = laporan(banding(a.duckdb, a.silver))
    Path(a.output).write_text(teks, encoding="utf-8")
    print(teks)


if __name__ == "__main__":
    main()
