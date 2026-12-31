"""#68: lengkapi Gold untuk wizard Dev 3 dan buat catatan serah terima.

Masukan : database hasil sensitivitas_gold.py (rekomendasi + sensitivitas +
          aturan produk) dan data transaksi sintetis.
Keluaran: salinan database dengan gold_produk_awal, nama jenis usaha yang
          seragam, serta docs/serah_terima_gold.md.
"""
import argparse
import os
import shutil
from pathlib import Path

import duckdb

WAJIB = ("gold_rekomendasi", "gold_sensitivitas", "gold_aturan_produk")

# sama dengan urutan app/data.py: rekomendasi()
SQL_CARI = """
    SELECT jenis_usaha, kecamatan, h3_8, skor, modal_awal, laba_realistis,
           bep_unit, balik_modal_pesimis, balik_modal_realistis,
           balik_modal_optimis
    FROM gold_rekomendasi
    WHERE modal_awal <= ? AND lower(trim(kategori_minat)) = ?
      AND kabupaten = ?
    ORDER BY skor DESC NULLS LAST,
             CASE WHEN skor IS NULL THEN modal_awal END,
             h3_8, jenis_usaha
    LIMIT 5
"""


def buat_produk_awal(con, item: str, transaksi: str) -> None:
    """5 produk tersering per jenis usaha; harga = rata-rata data sintetis."""
    con.read_parquet(f"{item}/*.parquet").create_view("v_item")
    con.read_parquet(f"{transaksi}/*.parquet").create_view("v_trx")
    con.execute("""
        CREATE OR REPLACE TABLE gold_produk_awal AS
        WITH valid AS (
            SELECT DISTINCT id_trx,
                   regexp_replace(jenis_usaha, ' HP$', '') AS jenis_usaha
            FROM v_trx
            WHERE total >= 0 AND waktu_trx <= current_localtimestamp()
        ),
        hitung AS (
            SELECT jenis_usaha, produk,
                   count(DISTINCT id_trx) AS frekuensi,
                   avg(harga_satuan) AS harga_rata_rata
            FROM v_item JOIN valid USING (id_trx)
            WHERE trim(produk) <> ''
            GROUP BY 1, 2
        )
        SELECT jenis_usaha, produk,
               (row_number() OVER (PARTITION BY jenis_usaha
                ORDER BY frekuensi DESC, produk))::INTEGER AS peringkat,
               frekuensi, harga_rata_rata
        FROM hitung
        QUALIFY peringkat <= 5
        ORDER BY jenis_usaha, peringkat
    """)
    con.execute("DROP VIEW v_item")
    con.execute("DROP VIEW v_trx")


def siapkan(masukan, keluaran, item, transaksi) -> None:
    masukan, keluaran = Path(masukan), Path(keluaran)
    if not masukan.is_file():
        raise FileNotFoundError(masukan)
    if masukan.resolve() == keluaran.resolve():
        raise ValueError("Keluaran harus berbeda dari masukan")
    keluaran.parent.mkdir(parents=True, exist_ok=True)
    tmp = keluaran.with_suffix(".tmp")
    shutil.copyfile(masukan, tmp)
    try:
        with duckdb.connect(str(tmp)) as con:
            ada = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
            kurang = [t for t in WAJIB if t not in ada]
            if kurang:
                raise ValueError(f"Tabel belum ada: {', '.join(kurang)}")
            # samakan nama dengan gold_rekomendasi (tanpa " HP")
            con.execute("UPDATE gold_aturan_produk SET jenis_usaha = "
                        "regexp_replace(jenis_usaha, ' HP$', '')")
            buat_produk_awal(con, Path(item).as_posix(),
                             Path(transaksi).as_posix())
            tanpa = con.execute("""
                SELECT DISTINCT jenis_usaha FROM gold_rekomendasi
                WHERE jenis_usaha NOT IN
                      (SELECT jenis_usaha FROM gold_produk_awal)
            """).fetchall()
            if tanpa:
                raise ValueError(f"Jenis usaha tanpa produk: {tanpa}")
        os.replace(tmp, keluaran)
    finally:
        tmp.unlink(missing_ok=True)


def catatan(db, modal=30_000_000, minat="kuliner",
            wilayah="Kota Bandung") -> str:
    def nilai(x):
        if x is None:
            return "-"
        return f"{x:,.1f}" if isinstance(x, float) else str(x)

    with duckdb.connect(str(db), read_only=True) as con:
        hasil = con.execute(SQL_CARI, [modal, minat, wilayah])
        kolom = [d[0] for d in hasil.description]
        baris = hasil.fetchall()
        tabel = []
        for (nama,) in con.execute("SHOW TABLES").fetchall():
            n = con.execute(f'SELECT count(*) FROM "{nama}"').fetchone()[0]
            cols = ", ".join(r[0] for r in
                             con.execute(f'DESCRIBE "{nama}"').fetchall())
            tabel.append(f"| {nama} | {n} | {cols} |")
        jenis = sorted({r[0] for r in baris})
        produk = {j: ", ".join(r[0] for r in con.execute(
            "SELECT produk FROM gold_produk_awal WHERE jenis_usaha = ? "
            "ORDER BY peringkat", [j]).fetchall()) for j in jenis}

    teks = ["# Serah terima Gold ke Dev 3, Issue #68", "",
            "## Tabel dan kolom", "| Tabel | Baris | Kolom |", "|---|---|---|",
            *tabel, "", "## Contoh pencarian",
            f"Modal maksimum Rp{modal:,}, minat {minat}, wilayah {wilayah}. "
            f"Hasil: {len(baris)} baris. Urutan sama dengan app/data.py.", "",
            "| " + " | ".join(kolom) + " |", "|" + "---|" * len(kolom)]
    teks += ["| " + " | ".join(nilai(v) for v in r) + " |" for r in baris]
    teks += ["", "## Produk awal untuk hasil di atas"]
    teks += [f"- {j}: {produk[j]}" for j in jenis]
    teks += ["", "## Masih simulasi atau belum tersedia",
             "- Biaya berasal dari CSV acuan atau asumsi.",
             "- Penjualan (Q), laba, BEP, dan balik modal adalah simulasi.",
             "- Skor adalah prototipe berbasis data usaha OSM.",
             "- Produk dan harga rata-rata berasal dari transaksi sintetis, "
             "bukan harga_produk.csv seperti di kontrak.",
             "- Balik modal kosong (-) berarti belum balik modal.",
             "- Data bangunan, jalan, dan omzet POS belum dipakai.", ""]
    return "\n".join(teks)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="data/gold/gold_p3_keuangan.duckdb")
    p.add_argument("--output", default="dist/gold_p3_keuangan.duckdb")
    p.add_argument("--item", default="data/bronze/item_transaksi")
    p.add_argument("--transaksi", default="data/bronze/transaksi_pos")
    p.add_argument("--catatan", default="docs/serah_terima_gold.md")
    a = p.parse_args()
    siapkan(a.input, a.output, a.item, a.transaksi)
    teks = catatan(a.output)
    Path(a.catatan).write_text(teks, encoding="utf-8")
    print(teks)


if __name__ == "__main__":
    main()
