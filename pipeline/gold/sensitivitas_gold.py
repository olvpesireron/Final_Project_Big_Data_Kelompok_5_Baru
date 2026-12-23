"""R2 P3 (#45/#46): analisis sensitivitas dan materialisasi ke Gold.

BEP/laba/payback tiga skenario tetap memakai keuangan.py milik R2.
Analisis sensitivitas mengubah satu faktor per baris; tidak mengubah
data POS, metode skor, atau tabel Gold lain. Q agregat per kabupaten
adalah median Q kandidat, bukan penjumlahan volume usaha.
"""
from __future__ import annotations

import argparse
import csv
import math
import shutil
import os
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline.gold.keuangan import bep

VARIABEL = ("harga", "penjualan", "sewa", "biaya_var")
BIAYA_TETAP = (
    "biaya_tetap_sewa", "biaya_tetap_gaji", "biaya_tetap_listrik",
    "biaya_tetap_air", "biaya_tetap_internet",
)
MODAL = ("modal_peralatan", "modal_renovasi", "modal_stok_awal", "modal_izin")


def _nilai_keuangan(biaya_tetap, harga, biaya_var, modal, q):
    hasil = bep(biaya_tetap, harga, biaya_var, modal, q)
    # Kontrak bep() lama mengembalikan laba=None bila margin tidak positif.
    # Analisis sensitivitas perlu tetap memperlihatkan rugi aritmetis
    # pada keadaan tersebut, tanpa mengarang BEP/payback.
    laba = (harga - biaya_var) * q - biaya_tetap
    return {
        "laba": laba,
        "bep_unit": hasil["bep_unit"],
        "balik_modal": hasil["balik_modal_bulan"],
        "catatan": hasil["catatan"] or "laba positif",
    }


def analisis_sensitivitas(biaya_tetap: float, harga: float, biaya_var: float,
                         modal: float, q: float, sewa: float,
                         persen: int = 10) -> list[dict]:
    """Ubah harga, volume Q, sewa, dan biaya variabel secara terpisah.

    Parameter biaya dalam rupiah, Q dalam unit/bulan; sewa adalah bagian
    dari biaya tetap. Tidak memaksa Q atau laba mencapai BEP.
    Perbandingan payback hanya ada bila baseline dan skenario sama-sama
    memiliki laba positif. Fungsi ini tidak bergantung pada DuckDB/Spark.
    """
    angka = (biaya_tetap, harga, biaya_var, modal, q, sewa)
    if any(not math.isfinite(x) or x < 0 for x in angka):
        raise ValueError("Input keuangan harus finite dan tidak negatif")
    if harga <= 0:
        raise ValueError("Harga jual harus positif")
    if sewa > biaya_tetap:
        raise ValueError("Sewa tidak boleh melebihi biaya tetap")
    if not isinstance(persen, int) or not 0 < persen < 100:
        raise ValueError("Persen harus bilangan bulat antara 1 dan 99")

    dasar = _nilai_keuangan(biaya_tetap, harga, biaya_var, modal, q)
    hasil = []
    for variabel in VARIABEL:
        for perubahan in (-persen, persen):
            faktor = 1 + perubahan / 100
            h, v, bt, qty = harga, biaya_var, biaya_tetap, q
            if variabel == "harga":
                h *= faktor
            elif variabel == "penjualan":
                qty *= faktor
            elif variabel == "sewa":
                # Ubah sewa saja, bukan seluruh biaya tetap.
                bt = biaya_tetap - sewa + sewa * faktor
            elif variabel == "biaya_var":
                v *= faktor
            r = _nilai_keuangan(bt, h, v, modal, qty)
            baseline_payback = dasar["balik_modal"]
            payback = r["balik_modal"]
            hasil.append({
                "variabel": variabel,
                "perubahan_persen": perubahan,
                "balik_modal_realistis": payback,
                "laba_realistis": r["laba"],
                "bep_unit": r["bep_unit"],
                "laba_baseline": dasar["laba"],
                "balik_modal_baseline": baseline_payback,
                "delta_laba": r["laba"] - dasar["laba"],
                "delta_balik_modal": (
                    payback - baseline_payback
                    if payback is not None and baseline_payback is not None
                    else None
                ),
                "q_baseline": q,
                "q_skenario": qty,
                "catatan": r["catatan"],
            })
    return hasil


def _baca_referensi(path):
    biaya = defaultdict(dict)
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            jenis = row["jenis_usaha"].strip().removesuffix(" HP")
            komponen = row["komponen"].strip()
            nilai = float(row["nilai"])
            if komponen in biaya[jenis] or not math.isfinite(nilai) or nilai < 0:
                raise ValueError(f"Referensi biaya tidak valid: {jenis}/{komponen}")
            biaya[jenis][komponen] = nilai
    wajib = set(BIAYA_TETAP) | set(MODAL) | {
        "harga_jual_rata_rata", "biaya_variabel_per_unit"
    }
    if not biaya:
        raise ValueError("CSV referensi kosong")
    for jenis, komponen in biaya.items():
        if not wajib <= set(komponen):
            raise ValueError(f"Komponen referensi tidak lengkap: {jenis}")
    return biaya


def _siapkan_baris(db, biaya):
    # Satu baseline untuk tiap pasangan jenis usaha/kabupaten.
    # MEDIAN tidak menjumlahkan kandidat lokasi alternatif.
    invalid_q = db.execute("""
        SELECT count(*) FROM gold_rekomendasi
        WHERE q_realistis IS NULL OR NOT isfinite(q_realistis) OR q_realistis < 0
    """).fetchone()[0]
    if invalid_q:
        raise ValueError("Q kandidat NULL, negatif, atau tidak finite")
    grup = db.execute("""
        SELECT jenis_usaha, kabupaten, modal_awal, biaya_tetap, harga,
            biaya_var, median(q_realistis)::DOUBLE AS q,
            count(*)::BIGINT AS n_sel,
            count(q_realistis)::BIGINT AS n_q,
            count(DISTINCT h3_8)::BIGINT AS h3_unik
        FROM gold_rekomendasi
        GROUP BY jenis_usaha, kabupaten, modal_awal, biaya_tetap, harga, biaya_var
        ORDER BY jenis_usaha, kabupaten
    """).fetchall()
    if not grup:
        raise ValueError("gold_rekomendasi kosong")
    hasil = []
    seen = set()
    for jenis, kabupaten, modal, tetap, harga, var, q, n_sel, n_q, h3_unik in grup:
        if None in (jenis, kabupaten, modal, tetap, harga, var, q):
            raise ValueError("Baseline Gold memiliki nilai NULL; Q aktual/simulasi harus tersedia")
        if n_q != n_sel or h3_unik != n_sel:
            raise ValueError(f"Q tidak lengkap atau H3 duplikat: {jenis}/{kabupaten}")
        key = (jenis, kabupaten)
        if key in seen:
            raise ValueError(f"Parameter biaya berbeda antar sel: {jenis}/{kabupaten}")
        seen.add(key)
        if jenis not in biaya:
            raise ValueError(f"Jenis usaha tidak ada di CSV: {jenis}")
        v = biaya[jenis]
        expected = (
            round(sum(v[k] for k in MODAL)),
            sum(v[k] for k in BIAYA_TETAP),
            v["harga_jual_rata_rata"],
            v["biaya_variabel_per_unit"],
        )
        # Jangan campur biaya/sewa dari versi atau faktor wilayah lain.
        if not all(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)
                   for a, b in zip((modal, tetap, harga, var), expected)):
            raise ValueError(
                f"Biaya Gold berbeda dari CSV: {jenis}/{kabupaten}; "
                "gunakan referensi yang sama atau sesuaikan faktor wilayah dahulu"
            )
        for r in analisis_sensitivitas(tetap, harga, var, modal, q, v["biaya_tetap_sewa"]):
            hasil.append((
                jenis, kabupaten, r["variabel"], r["perubahan_persen"],
                r["balik_modal_realistis"], r["laba_realistis"], r["bep_unit"],
                r["laba_baseline"], r["balik_modal_baseline"], r["delta_laba"],
                r["delta_balik_modal"], r["q_baseline"], r["q_skenario"],
                n_sel, r["catatan"],
            ))
    return hasil, len(seen)


def bangun_sensitivitas(input_db, output_db, referensi):
    """Salin DB sumber dan bentuk tabel tambahan; input tetap utuh."""
    import duckdb

    input_db = Path(input_db)
    output_db = Path(output_db)
    if not input_db.is_file():
        raise FileNotFoundError(input_db)
    if output_db.exists():
        raise FileExistsError(output_db)
    output_db.parent.mkdir(parents=True, exist_ok=True)
    biaya = _baca_referensi(referensi)

    with TemporaryDirectory(prefix=".p3_gold_", dir=output_db.parent) as temp:
        tmp = Path(temp) / "gold_tmp.duckdb"
        shutil.copyfile(input_db, tmp)
        with duckdb.connect(str(tmp)) as db:
            data, grup = _siapkan_baris(db, biaya)
            db.execute("BEGIN TRANSACTION")
            db.execute("""
                CREATE OR REPLACE TABLE gold_sensitivitas (
                    jenis_usaha VARCHAR NOT NULL,
                    kabupaten VARCHAR NOT NULL,
                    variabel VARCHAR NOT NULL,
                    perubahan_persen INTEGER NOT NULL,
                    balik_modal_realistis DOUBLE,
                    laba_realistis DOUBLE NOT NULL,
                    bep_unit DOUBLE,
                    laba_baseline DOUBLE NOT NULL,
                    balik_modal_baseline DOUBLE,
                    delta_laba DOUBLE NOT NULL,
                    delta_balik_modal DOUBLE,
                    q_baseline DOUBLE NOT NULL,
                    q_skenario DOUBLE NOT NULL,
                    n_sel BIGINT NOT NULL,
                    catatan VARCHAR NOT NULL,
                    PRIMARY KEY (jenis_usaha, kabupaten, variabel, perubahan_persen)
                )
            """)
            db.executemany(
                "INSERT INTO gold_sensitivitas VALUES (" + ",".join(["?"] * 15) + ")",
                data,
            )
            db.execute("COMMIT")

        with duckdb.connect(str(tmp), read_only=True) as check:
            n, unik = check.execute("""
                SELECT count(*),
                    count(DISTINCT (jenis_usaha, kabupaten, variabel, perubahan_persen))
                FROM gold_sensitivitas
            """).fetchone()
            if n != grup * 8 or unik != n:
                raise ValueError("Jumlah hasil sensitivitas tidak konsisten")
            invalid = check.execute("""
                SELECT count(*) FROM gold_sensitivitas
                WHERE (laba_realistis <= 0 AND balik_modal_realistis IS NOT NULL)
                    OR (laba_realistis > 0 AND balik_modal_realistis IS NULL)
                    OR perubahan_persen NOT IN (-10,10)
                    OR abs(delta_laba - (laba_realistis - laba_baseline)) > 0.00001
            """).fetchone()[0]
            if invalid:
                raise ValueError("Validasi sensitivitas gagal")
        if output_db.exists():
            raise FileExistsError(output_db)
        os.replace(tmp, output_db)
    print("GRUP JENIS/KABUPATEN:", grup)
    print("VARIABEL SENSITIVITAS:", ", ".join(VARIABEL))
    print("TOTAL SENSITIVITAS:", n)
    print("SENSITIVITY GOLD VALIDATION SUCCESS")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/gold/gold_silver.duckdb")
    parser.add_argument("--biaya", default="data/referensi/biaya_usaha_demo.csv")
    parser.add_argument("--output", default="data/gold/gold_p3_keuangan.duckdb")
    args = parser.parse_args()
    bangun_sensitivitas(args.input, args.output, args.biaya)


if __name__ == "__main__":
    main()
