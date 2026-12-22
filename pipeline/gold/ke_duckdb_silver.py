"""P2: Gold dari Silver OSM dengan prototipe skor dan simulasi penjualan.

Tetap kompatibel dengan lima tabel P2. Data usaha/wilayah berasal dari
Silver; skor bukan pengukuran permintaan; seluruh Q adalah asumsi.
POS, bangunan, dan jalan yang belum tersedia tetap NULL.
"""
import argparse
import csv
import math
import os
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import h3

if __package__:
    from pipeline.gold.keuangan import tiga_skenario
else:
    # Mendukung workflow yang menjalankan file Python secara langsung.
    from keuangan import tiga_skenario


# Unit = produk/layanan contoh yang sama dengan referensi harga/HPP.
# Kapasitas per hari adalah asumsi skenario, bukan omzet UMKM mitra.
# Hari operasi 26/bulan juga asumsi. Nilai tidak ditentukan dari BEP.
KAPASITAS_HARIAN = {
    "Warung makan": (60, "porsi"),
    "Kedai kopi": (40, "gelas"),
    "Toko kelontong": (30, "kg beras"),
    "Laundry": (40, "kg cucian"),
    "Bengkel motor": (8, "servis + oli"),
    "Konter pulsa dan aksesori": (30, "transaksi pulsa 25 ribu"),
    "Fotokopi dan percetakan": (500, "lembar A4"),
    "Pangkas rambut": (15, "potong rambut"),
    "Toko roti dan kue": (75, "pcs roti"),
    "Katering": (60, "porsi"),
    "Toko bangunan": (10, "sak semen 50 kg"),
    "Toko pakaian": (6, "pcs pakaian"),
}
KOMPONEN = {
    "modal_peralatan", "modal_renovasi", "modal_stok_awal", "modal_izin",
    "biaya_tetap_sewa", "biaya_tetap_gaji", "biaya_tetap_listrik",
    "biaya_tetap_air", "biaya_tetap_internet",
    "harga_jual_rata_rata", "biaya_variabel_per_unit",
}
NAMA_SKENARIO = ("pesimis", "realistis", "optimis")
SILVER_TABLES = (
    "silver_h3_usaha_agregat",
    "silver_h3_res6_usaha_agregat",
    "silver_wilayah_h3",
)


def baca_biaya(path):
    """Baca CSV terbaru langsung; jangan tarik nominal dari fixture lama."""
    biaya = defaultdict(dict)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"jenis_usaha", "komponen", "nilai", "sumber"} <= set(
            reader.fieldnames or []
        ):
            raise ValueError("Header referensi biaya tidak lengkap")
        for r in reader:
            jenis = r["jenis_usaha"].strip().removesuffix(" HP")
            komponen = r["komponen"].strip()
            nilai = float(r["nilai"])
            if (komponen in biaya[jenis] or not math.isfinite(nilai)
                    or nilai < 0 or not r["sumber"].strip()):
                raise ValueError(f"Referensi biaya tidak valid: {jenis}/{komponen}")
            biaya[jenis][komponen] = nilai
    if set(biaya) != set(KAPASITAS_HARIAN):
        raise ValueError("Referensi harus berisi 12 jenis usaha kanonik")
    for jenis, v in biaya.items():
        if set(v) != KOMPONEN:
            raise ValueError(f"Komponen biaya tidak lengkap: {jenis}")
        if not v["harga_jual_rata_rata"] > v["biaya_variabel_per_unit"]:
            raise ValueError(f"Margin unit harus positif: {jenis}")
    return biaya


def bangun_gold(db, silver, biaya, expected_cells, expected_usaha):
    # Snapshot template hanya digunakan untuk skema dan kategori minat,
    # bukan angka OSM atau penjualan demo.
    kategori = dict(db.execute("""
        SELECT DISTINCT jenis_usaha, kategori_minat
        FROM gold_rekomendasi
    """).fetchall())
    if set(kategori) != set(biaya):
        raise ValueError("Kategori fixture tidak cocok dengan referensi biaya")

    for name in SILVER_TABLES:
        folder = Path(silver) / name
        if not list(folder.glob("*.parquet")):
            raise FileNotFoundError(f"Parquet Silver tidak ditemukan: {folder}")
        db.read_parquet(str(folder / "*.parquet")).create_view(name)

    wilayah = db.execute("""
        SELECT h3_res8, h3_res6 FROM silver_wilayah_h3
        ORDER BY h3_res8
    """).fetchall()
    if not wilayah or any(cell is None or parent is None for cell, parent in wilayah):
        raise ValueError("H3 wilayah kosong")
    induk = dict(wilayah)
    if len(induk) != len(wilayah):
        raise ValueError("H3 wilayah duplikat")
    if any(not h3.is_valid_cell(cell) or h3.get_resolution(cell) != 8
           or h3.cell_to_parent(cell, 6) != parent
           for cell, parent in wilayah):
        raise ValueError("Resolusi atau induk H3 wilayah tidak valid")

    if len(wilayah) != expected_cells:
        raise ValueError(f"Sel Silver {len(wilayah)} != target {expected_cells}")

    fakta = Counter()
    parent_from_res8 = Counter()
    for cell, parent, jenis, jumlah in db.execute("""
        SELECT h3_res8, h3_res6,
            regexp_replace(kategori_umkm, ' HP$', '') AS jenis,
            SUM(jumlah_usaha)::BIGINT AS jumlah
        FROM silver_h3_usaha_agregat
        GROUP BY 1, 2, 3
    """).fetchall():
        if (cell not in induk or induk[cell] != parent or jenis not in biaya
                or jumlah is None or jumlah < 0):
            raise ValueError(f"Agregat Silver tidak valid: {cell}/{jenis}")
        fakta[cell, jenis] += jumlah
        parent_from_res8[parent, jenis] += jumlah

    parent_silver = Counter()
    for parent, jenis, jumlah in db.execute("""
        SELECT h3_res6, regexp_replace(kategori_umkm, ' HP$', '') AS jenis,
            SUM(jumlah_usaha)::BIGINT AS jumlah
        FROM silver_h3_res6_usaha_agregat
        GROUP BY 1, 2
    """).fetchall():
        if jenis not in biaya or jumlah is None or jumlah < 0:
            raise ValueError("Agregat res6 tidak valid")
        parent_silver[parent, jenis] += jumlah
    if parent_from_res8 != parent_silver:
        raise ValueError("Agregat res8 dan res6 tidak konsisten")
    total = sum(fakta.values())
    if total != expected_usaha:
        raise ValueError(f"Total usaha Silver {total} != target {expected_usaha}")

    db.execute("DELETE FROM demo_info")
    db.execute("""
        INSERT INTO demo_info VALUES (
            true,
            'OSM Silver asli; biaya = acuan/estimasi; skor = prototipe OSM '
            '0-100 (bukan permintaan atau metode dosen yang disetujui); '
            'Q dan laba = simulasi kapasitas 26 hari/bulan, bukan POS; '
            'pesaing sekitar = sel + tetangga H3 k=1 dalam cakupan Silver; '
            'bangunan, jalan, omzet, transaksi aktual belum tersedia'
        )
    """)

    db.execute("DELETE FROM gold_sel_h3")
    db.execute("""
        INSERT INTO gold_sel_h3
        SELECT h3_res8, h3_res6, lat, lon,
            'Jawa Barat', 'Kota Bandung',
            COALESCE(nama_kecamatan, '(tidak diketahui)'),
            NULL, NULL, NULL
        FROM silver_wilayah_h3
    """)

    # Pesaing lokal: cakupan Silver saja, tidak menafsirkan sel yang
    # berada di luar cakupan Kota Bandung sebagai nol usaha.
    cells = set(induk)
    tetangga = {
        cell: sorted(set(h3.grid_disk(cell, 1)) & cells)
        for cell in sorted(cells)
    }
    total_per_sel = Counter()
    for (cell, jenis), jumlah in fakta.items():
        total_per_sel[cell] += jumlah
    aktivitas = {
        cell: sum(total_per_sel[n] for n in ring) / len(ring)
        for cell, ring in tetangga.items()
    }
    max_log = max(math.log1p(x) for x in aktivitas.values())

    # Prototipe: aktivitas komersial terpetakan sebagai proksi (bukan
    # populasi/pembeli). Normalisasi logaritmik membatasi outlier.
    # Skor = 100 * [log(1+A)/max(log(1+A))] / (1+C)
    # A: rerata semua usaha per sel di ring k=1, C: rerata pesaing
    # jenis yang sama per sel di ring. Rerata mengurangi efek batas
    # cakupan. Skor tinggi berarti aktivitas relatif tinggi dan
    # kompetisi relatif rendah menurut OSM, bukan jaminan usaha sukses.
    lokasi = {
        cell: (parent, kec, kab)
        for cell, parent, kec, kab in db.execute("""
            SELECT h3_8, h3_6, kecamatan, kabupaten FROM gold_sel_h3
        """).fetchall()
    }

    rekom = []
    fakta_sel = []
    for cell in sorted(cells):
        parent, kec, kab = lokasi[cell]
        ring = tetangga[cell]
        indeks_aktivitas = math.log1p(aktivitas[cell]) / max_log if max_log else 0
        for jenis, v in sorted(biaya.items()):
            pesaing = sum(fakta[n, jenis] for n in ring)
            kepadatan_pesaing = pesaing / len(ring)
            skor = 100 * indeks_aktivitas / (1 + kepadatan_pesaing)

            modal = int(round(sum(v[k] for k in v if k.startswith("modal_"))))
            tetap = sum(v[k] for k in v if k.startswith("biaya_tetap_"))
            harga = v["harga_jual_rata_rata"]
            var = v["biaya_variabel_per_unit"]

            # Q simulasi: kapasitas per hari x hari operasi x utilisasi
            # asumsi 40%-100% mengikuti skor. Tidak dipaksa di atas BEP.
            # Jika tidak ada aktivitas OSM yang tercatat di ring, Q=0
            # dalam skenario ini, bukan klaim bahwa permintaan nyata nol.
            kapasitas, unit = KAPASITAS_HARIAN[jenis]
            q = round(kapasitas * 26 * (0.4 + 0.6 * skor / 100))
            if not aktivitas[cell]:
                q = 0

            s = tiga_skenario(tetap, harga, var, modal, q)
            rekom.append((
                cell, parent, kec, kab, jenis, kategori[jenis],
                skor, pesaing, None, modal, tetap, harga, var, float(q),
                s["realistis"]["bep_unit"],
                *(s[k]["laba"] for k in NAMA_SKENARIO),
                *(s[k]["balik_modal_bulan"] for k in NAMA_SKENARIO),
            ))
            # Fakta agregasi menggunakan jumlah di SEL SENDIRI.
            # Menjumlahkan n_pesaing_sekitar akan menghitung usaha
            # yang masuk beberapa ring berkali-kali.
            fakta_sel.append((cell, jenis, fakta[cell, jenis]))

    db.execute("DELETE FROM gold_rekomendasi")
    db.executemany("""
        INSERT INTO gold_rekomendasi (
            h3_8, h3_6, kecamatan, kabupaten, jenis_usaha, kategori_minat,
            skor, n_pesaing_sekitar, n_bangunan_sekitar,
            modal_awal, biaya_tetap, harga, biaya_var, q_realistis,
            bep_unit, laba_pesimis, laba_realistis, laba_optimis,
            balik_modal_pesimis, balik_modal_realistis, balik_modal_optimis
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rekom)

    db.execute("""
        CREATE TEMP TABLE fakta_sel (
            h3_8 VARCHAR, jenis_usaha VARCHAR, n_pesaing BIGINT
        )
    """)
    db.executemany("INSERT INTO fakta_sel VALUES (?,?,?)", fakta_sel)

    db.execute("DELETE FROM gold_cube_peluang")
    db.execute("""
        INSERT INTO gold_cube_peluang
        SELECT f.jenis_usaha, s.kabupaten, NULL AS bulan,
            (grouping_id(f.jenis_usaha, s.kabupaten) * 2 + 1)::INTEGER AS gid,
            SUM(f.n_pesaing)::BIGINT, NULL, NULL, NULL, NULL
        FROM fakta_sel f
        JOIN gold_sel_h3 s USING(h3_8)
        GROUP BY CUBE(f.jenis_usaha, s.kabupaten)
    """)

    db.execute("DELETE FROM gold_rollup_wilayah")
    db.execute("""
        INSERT INTO gold_rollup_wilayah
        SELECT s.provinsi, s.kabupaten, s.kecamatan, f.jenis_usaha,
            grouping_id(s.provinsi, s.kabupaten, s.kecamatan)::INTEGER AS gid,
            SUM(f.n_pesaing)::BIGINT, NULL, NULL, NULL, NULL
        FROM fakta_sel f
        JOIN gold_sel_h3 s USING(h3_8)
        GROUP BY GROUPING SETS (
            (f.jenis_usaha, s.provinsi, s.kabupaten, s.kecamatan),
            (f.jenis_usaha, s.provinsi, s.kabupaten),
            (f.jenis_usaha, s.provinsi),
            (f.jenis_usaha),
            (s.provinsi, s.kabupaten, s.kecamatan),
            (s.provinsi, s.kabupaten),
            (s.provinsi),
            ()
        )
    """)

    for name in SILVER_TABLES:
        db.execute(f"DROP VIEW {name}")

    return total


def validasi(output, expected_cells, expected_usaha):
    with duckdb.connect(str(output), read_only=True) as db:
        cells = db.execute("SELECT COUNT(*) FROM gold_sel_h3").fetchone()[0]
        rows, unique_rows = db.execute("""
            SELECT COUNT(*), COUNT(DISTINCT (h3_8, jenis_usaha))
            FROM gold_rekomendasi
        """).fetchone()
        cube = db.execute("""
            SELECT n_pesaing FROM gold_cube_peluang WHERE gid = 7
        """).fetchone()[0]
        rollup = db.execute("""
            SELECT n_pesaing FROM gold_rollup_wilayah
            WHERE gid = 7 AND jenis_usaha IS NULL
        """).fetchone()[0]

        assert cells == expected_cells
        assert rows == unique_rows == cells * len(KAPASITAS_HARIAN)
        assert cube == rollup == expected_usaha

        # Nilai wajib untuk wizard dan kalkulator.
        assert db.execute("""
            SELECT count(*) FROM gold_rekomendasi
            WHERE skor IS NULL OR NOT isfinite(skor)
                OR skor < 0 OR skor > 100
                OR q_realistis IS NULL OR q_realistis < 0
                OR bep_unit IS NULL OR bep_unit < 0
                OR laba_pesimis IS NULL OR laba_realistis IS NULL
                OR laba_optimis IS NULL
                OR laba_pesimis > laba_realistis
                OR laba_realistis > laba_optimis
                OR n_pesaing_sekitar < 0 OR n_pesaing_sekitar IS NULL
        """).fetchone()[0] == 0

        # Cek ulang rumus tiap skenario, termasuk NULL jika belum balik modal.
        for skenario, faktor in zip(NAMA_SKENARIO, (0.7, 1.0, 1.2)):
            assert db.execute(f"""
                SELECT count(*) FROM gold_rekomendasi
                WHERE abs(laba_{skenario} -
                    ((harga-biaya_var)*q_realistis*{faktor}-biaya_tetap)) > 0.00001
                OR (laba_{skenario} <= 0 AND balik_modal_{skenario} IS NOT NULL)
                OR (laba_{skenario} > 0 AND (
                    balik_modal_{skenario} IS NULL OR
                    abs(balik_modal_{skenario} - modal_awal/laba_{skenario}) > 0.00001))
            """).fetchone()[0] == 0

        # Data yang belum ada tidak boleh disulap menjadi nol/angka POS.
        for table in ("gold_cube_peluang", "gold_rollup_wilayah"):
            assert db.execute(f"""
                SELECT count(*) FROM {table}
                WHERE omzet IS NOT NULL OR n_trx IS NOT NULL
                    OR n_bangunan IS NOT NULL OR luas_bangunan IS NOT NULL
            """).fetchone()[0] == 0

        assert db.execute("""
            SELECT count(*) FROM gold_sel_h3
            WHERE n_bangunan IS NOT NULL OR luas_bangunan IS NOT NULL
                OR panjang_jalan_m IS NOT NULL
        """).fetchone()[0] == 0

        terisi = db.execute("""
            SELECT count(skor), count(q_realistis), count(bep_unit),
                count(laba_realistis), count(balik_modal_realistis)
            FROM gold_rekomendasi
        """).fetchone()
        print("TOTAL H3:", cells)
        print("TOTAL REKOMENDASI:", rows)
        print("TOTAL USAHA:", expected_usaha)
        print("CUBE TOTAL:", cube)
        print("ROLLUP TOTAL:", rollup)
        print("SKOR TERISI:", terisi[0])
        print("Q SIMULASI TERISI:", terisi[1])
        print("BEP TERISI:", terisi[2])
        print("LABA REALISTIS TERISI:", terisi[3])
        print("BALIK MODAL REALISTIS TERISI:", terisi[4])
        print("POS/BANGUNAN/JALAN: BELUM TERSEDIA")
        print("SILVER GOLD VALIDATION SUCCESS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", required=True)
    parser.add_argument("--silver", default="data/silver")
    parser.add_argument("--biaya", default="data/referensi/biaya_usaha_demo.csv")
    parser.add_argument("--output", default="data/gold/gold_silver.duckdb")
    # Target snapshot P2; sesuaikan secara eksplisit saat Silver diperbarui.
    parser.add_argument("--expected-cells", type=int, default=184)
    parser.add_argument("--expected-usaha", type=int, default=3127)
    args = parser.parse_args()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)

    biaya = baca_biaya(args.biaya)
    # Database baru diterbitkan hanya setelah validasi read-only sukses.
    with TemporaryDirectory(prefix=".gold_build_", dir=output.parent) as tempdir:
        tmp = Path(tempdir) / "gold_tmp.duckdb"
        shutil.copyfile(args.demo, tmp)
        with duckdb.connect(str(tmp)) as db:
            db.execute("BEGIN TRANSACTION")
            bangun_gold(db, args.silver, biaya, args.expected_cells, args.expected_usaha)
            db.execute("COMMIT")
        validasi(tmp, args.expected_cells, args.expected_usaha)
        if output.exists():
            raise FileExistsError(output)
        os.replace(tmp, output)
    print(f"OUTPUT: {output}")


if __name__ == "__main__":
    main()
