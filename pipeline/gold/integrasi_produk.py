"""Salin Gold keuangan, validasi skor #48, lalu tambahkan hasil #47 bila ada."""
import argparse
import math
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import h3

from pipeline.katalog_produk import KATALOG


def cek_skor(db):
    """Cek ulang skor dari jumlah pesaing tiap jenis dalam ring yang sama."""
    rows = db.execute("SELECT h3_8, jenis_usaha, skor, n_pesaing_sekitar FROM gold_rekomendasi").fetchall()
    cells = {cell for cell, _, _, _ in rows}
    kinds = {kind for _, kind, _, _ in rows}
    if not rows or len({(r[0], r[1]) for r in rows}) != len(cells) * len(kinds) or len(rows) != len(cells) * len(kinds):
        raise ValueError("Kandidat sel/jenis tidak lengkap atau duplikat.")
    rings = {cell: cells.intersection(h3.grid_disk(cell, 1)) for cell in cells}
    totals = dict.fromkeys(cells, 0)
    for cell, _, _, n in rows:
        if n is None or n < 0:
            raise ValueError("Jumlah pesaing tidak valid.")
        totals[cell] += n
    activity = {cell: math.log1p(totals[cell] / len(ring)) for cell, ring in rings.items()}
    maximum = max(activity.values())
    for cell, kind, score, competitors in rows:
        ring = rings[cell]
        expected = 100 * activity[cell] / maximum / (1 + competitors / len(ring)) if maximum else 0
        if score is None or not math.isclose(score, expected, abs_tol=1e-7):
            raise ValueError(f"Skor atau pesaing tidak cocok: {cell}, {kind}")
    return len(rows)


def gabung(source, output, rules=None, products=None):
    source, output = Path(source), Path(output)
    if not source.is_file():
        raise FileNotFoundError(source)
    if output.exists():
        raise FileExistsError(f"Gunakan nama keluaran baru: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder) / "gold.duckdb"
        shutil.copyfile(source, tmp)
        with duckdb.connect(str(tmp)) as db:
            kinds = {r[0] for r in db.execute("SELECT DISTINCT jenis_usaha FROM gold_rekomendasi").fetchall()}
            db.execute("CREATE OR REPLACE TABLE gold_katalog_simulasi(jenis_usaha VARCHAR, produk VARCHAR, harga BIGINT, PRIMARY KEY (jenis_usaha, produk))")
            db.executemany("INSERT INTO gold_katalog_simulasi VALUES (?, ?, ?)", [
                (kind.removesuffix(" HP"), product, price)
                for kind, group in KATALOG.items() for product, price, _ in group["produk"]
            ])
            if products:
                path = Path(products)
                db.execute("""
                    CREATE OR REPLACE TABLE gold_produk_awal AS
                    SELECT regexp_replace(jenis_usaha, ' HP$', '') AS jenis_usaha,
                           produk, peringkat, frekuensi, harga_rata_rata
                    FROM read_parquet(?)
                """, [str(path / "*.parquet") if path.is_dir() else str(path)])
                result = db.execute("SELECT jenis_usaha, produk, peringkat, frekuensi, harga_rata_rata FROM gold_produk_awal").fetchall()
                if not result or any(k not in kinds or not p or not p.strip() or not rank or rank < 1
                                     or not freq or freq < 1 or (price is not None and (price < 0 or not math.isfinite(price)))
                                     for k, p, rank, freq, price in result):
                    raise ValueError("Data produk awal tidak valid.")
            if rules:
                path = Path(rules)
                parquet = str(path / "*.parquet") if path.is_dir() else str(path)
                db.execute("""
                    CREATE OR REPLACE TABLE gold_aturan_produk AS
                    SELECT regexp_replace(jenis_usaha, ' HP$', '') AS jenis_usaha,
                           antecedent, consequent, support, confidence, lift, n_keranjang
                    FROM read_parquet(?)
                """, [parquet])
                checked = db.execute("""
                    SELECT jenis_usaha, antecedent, consequent, support, confidence, lift, n_keranjang
                    FROM gold_aturan_produk
                """).fetchall()
                if not checked:
                    raise ValueError("Parquet aturan kosong.")
                for kind, a, b, support, confidence, lift, n in checked:
                    if (kind not in kinds or not a or not b or not all(isinstance(v, str) and v.strip() for v in [*a, *b])
                            or set(a) & set(b) or not n or n < 1 or not all(v is not None and math.isfinite(v) for v in (support, confidence, lift))
                            or not (0 < support <= confidence <= 1 and lift > 1)):
                        raise ValueError(f"Aturan tidak valid untuk {kind}")
            print("Kandidat dengan skor terverifikasi:", cek_skor(db))
        with duckdb.connect(str(tmp), read_only=True) as db:
            print(db.execute("SHOW TABLES").fetchall())
        tmp.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="dist/gold_p3_keuangan.duckdb")
    parser.add_argument("--output", default="dist/gold_p4_produk.duckdb")
    parser.add_argument("--aturan", help="File atau folder Parquet aturan FP-Growth Chello")
    parser.add_argument("--produk", help="File atau folder Parquet produk awal")
    args = parser.parse_args()
    gabung(args.input, args.output, args.aturan, args.produk)
