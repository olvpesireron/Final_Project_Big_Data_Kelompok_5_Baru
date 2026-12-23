import argparse
import json
import random
import time

from bisect import bisect_left, bisect_right
from datetime import timedelta
from pathlib import Path

from pyspark.shell import spark
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def main():
    parser = argparse.ArgumentParser(
        description="Simulator transaksi kasir untuk Progres 3 Developer 1"
    )

    parser.add_argument(
        "--jumlah-transaksi",
        type=int,
        default=5000
    )

    parser.add_argument(
        "--ukuran-batch",
        type=int,
        default=500
    )

    parser.add_argument(
        "--interval-detik",
        type=float,
        default=3
    )

    parser.add_argument(
        "--persentase-terlambat",
        type=float,
        default=0.02
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    parser.add_argument(
        "--output",
        default="data/landing/pos"
    )

    args = parser.parse_args()

    if args.jumlah_transaksi <= 0 or args.ukuran_batch <= 0:
        raise ValueError("Jumlah transaksi dan ukuran batch harus lebih dari 0.")

    if not 0 <= args.persentase_terlambat < 1:
        raise ValueError("Persentase terlambat harus antara 0 dan kurang dari 1.")

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Jangan menimpa file simulasi sebelumnya.
    file_lama = list(output_dir.glob("*.json"))

    if file_lama:
        raise FileExistsError(
            f"Folder {output_dir} masih memiliki {len(file_lama)} file JSON. "
            "Gunakan folder output kosong agar data tidak tercampur."
        )

    spark = (
        SparkSession.builder
        .appName("SimulatorTransaksiKasirW3")
        .master("local[2]")
        .config("spark.driver.memory", "2g")
        .config("spark.sql.session.timeZone", "Asia/Jakarta")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    try:
        sumber = spark.read.parquet("data/bronze/transaksi_pos")

        # Transaksi negatif adalah data kotor, bukan omzet yang valid.
        valid = (
            sumber
            .filter(
                F.col("total").isNotNull()
                & (F.col("total") > 0)
                & F.col("waktu_trx").isNotNull()
                & F.col("h3_8").isNotNull()
                & F.col("jenis_usaha").isNotNull()
            )
            .select(
                "id_trx",
                "id_umkm",
                "waktu_trx",
                "total",
                "metode_bayar",
                "h3_8",
                "jenis_usaha"
            )
        )

        jumlah_valid = valid.count()

        if jumlah_valid < args.jumlah_transaksi:
            raise ValueError(
                f"Transaksi valid hanya {jumlah_valid}, "
                f"sedangkan diminta {args.jumlah_transaksi}."
            )

        # Pemilihan deterministik agar hasil bisa direproduksi.
        data = (
            valid
            .orderBy(F.xxhash64("id_trx"))
            .limit(args.jumlah_transaksi)
            .collect()
        )

        records = []

        for row in data:
            records.append({
                "id_trx": int(row["id_trx"]),
                "id_umkm": int(row["id_umkm"]),
                "waktu_trx": row["waktu_trx"],
                "total": int(row["total"]),
                "metode_bayar": row["metode_bayar"],
                "h3_8": row["h3_8"],
                "jenis_usaha": row["jenis_usaha"]
            })

        # Urutkan berdasarkan waktu kejadian transaksi.
        records.sort(
            key=lambda x: (x["waktu_trx"], x["id_trx"])
        )

        rng = random.Random(args.seed)

        jumlah_terlambat = round(
            args.jumlah_transaksi * args.persentase_terlambat
        )

        waktu_maksimum = max(
            r["waktu_trx"] for r in records
        )

        # Kandidat late arrival harus punya cukup transaksi
        # setelahnya untuk memajukan event-time.
        kandidat = [
            i for i, r in enumerate(records)
            if r["waktu_trx"] <= waktu_maksimum - timedelta(minutes=120)
        ]

        if len(kandidat) < jumlah_terlambat:
            raise ValueError(
                "Tidak cukup kandidat transaksi untuk membuat "
                "late arrival 30–120 menit."
            )

                # Gunakan semua transaksi sebagai calon anchor sementara.
        waktu_semua = [
            r["waktu_trx"] for r in records
        ]

        kandidat_layak = []

        for i, r in enumerate(records):
            batas_awal = r["waktu_trx"] + timedelta(minutes=30)
            batas_akhir = r["waktu_trx"] + timedelta(minutes=120)

            kiri = bisect_left(waktu_semua, batas_awal)
            kanan = bisect_right(waktu_semua, batas_akhir)

            # Minimal ada satu transaksi lain dalam rentang.
            if kanan > kiri:
                kandidat_layak.append(i)

        if len(kandidat_layak) < jumlah_terlambat:
            raise ValueError("Kandidat late arrival tidak mencukupi.")

        indeks_terlambat = set(
            rng.sample(kandidat_layak, jumlah_terlambat)
        )

        normal = [
            r for i, r in enumerate(records)
            if i not in indeks_terlambat
        ]

        waktu_normal = [r["waktu_trx"] for r in normal]
        jadwal = []

        # Cari transaksi yang memiliki anchor dalam rentang 30–120 menit.
        kandidat_layak = []

        for i, r in enumerate(records):
            batas_awal = (
                r["waktu_trx"] + timedelta(minutes=30)
            )
            batas_akhir = (
                r["waktu_trx"] + timedelta(minutes=120)
            )

            posisi_awal = bisect_left(
                waktu_normal, batas_awal
            )
            posisi_akhir = bisect_right(
                waktu_normal, batas_akhir
            )

            if posisi_awal < posisi_akhir:
                kandidat_layak.append(i)

        if len(kandidat_layak) < jumlah_terlambat:
            raise ValueError(
                f"Kandidat late arrival yang layak hanya "
                f"{len(kandidat_layak)}, dibutuhkan "
                f"{jumlah_terlambat}."
            )

        indeks_terlambat = set(
            rng.sample(kandidat_layak, jumlah_terlambat)
        )

        # Pisahkan transaksi normal dan terlambat.
        normal = [
            r for i, r in enumerate(records)
            if i not in indeks_terlambat
        ]

        waktu_normal = [
            r["waktu_trx"] for r in normal
        ]

        jadwal = []

        # Transaksi normal datang mengikuti event-time.
        for r in normal:
            jadwal.append((
                r["waktu_trx"],
                0,
                r["waktu_trx"],
                r
            ))

        # Transaksi terlambat datang 30–120 menit setelah event-time.
        for i in indeks_terlambat:
            r = records[i]

            batas_awal = (
                r["waktu_trx"] + timedelta(minutes=30)
            )
            batas_akhir = (
                r["waktu_trx"] + timedelta(minutes=120)
            )

            posisi_awal = bisect_left(
                waktu_normal, batas_awal
            )
            posisi_akhir = bisect_right(
                waktu_normal, batas_akhir
            )

            pilihan_anchor = waktu_normal[
                posisi_awal:posisi_akhir
            ]

            waktu_kedatangan = rng.choice(
                pilihan_anchor
            )

            keterlambatan = int(
                (
                    waktu_kedatangan - r["waktu_trx"]
                ).total_seconds() // 60
            )

            jadwal.append((
                waktu_kedatangan,
                1,
                r["waktu_trx"],
                {
                    **r,
                    "simulasi_terlambat": True,
                    "keterlambatan_menit": keterlambatan
                }
            ))

        # Normal diproses lebih dahulu jika waktu kedatangan sama.
        jadwal.sort(
            key=lambda x: (x[0], x[1], x[2], x[3]["id_trx"])
        )

        hasil = []

        for _, prioritas, _, r in jadwal:
            if prioritas == 0:
                r = {
                    **r,
                    "simulasi_terlambat": False,
                    "keterlambatan_menit": 0
                }

            hasil.append(r)

        print("\n===== SIMULATOR TRANSAKSI POS =====")
        print("Transaksi valid tersedia :", jumlah_valid)
        print("Transaksi yang disimulasikan:", len(hasil))
        print("Transaksi terlambat       :", jumlah_terlambat)
        print(
            "Persentase terlambat      :",
            f"{jumlah_terlambat / len(hasil) * 100:.2f}%"
        )
        print("Ukuran batch              :", args.ukuran_batch)
        print("Interval antar file       :", args.interval_detik, "detik")
        print("Folder output             :", output_dir)

        # File JSON ditulis atomik agar tidak terbaca saat belum lengkap.
        total_batch = (
            len(hasil) + args.ukuran_batch - 1
        ) // args.ukuran_batch

        for nomor in range(total_batch):
            awal = nomor * args.ukuran_batch
            akhir = awal + args.ukuran_batch
            potongan = hasil[awal:akhir]

            nama_file = f"batch_{nomor + 1:05d}.json"
            file_final = output_dir / nama_file
            file_sementara = output_dir / (nama_file + ".tmp")

            with file_sementara.open("w", encoding="utf-8") as f:
                for r in potongan:
                    payload = {
                        **r,
                        "waktu_trx": r["waktu_trx"].strftime(
                            "%Y-%m-%d %H:%M:%S"
                        )
                    }

                    f.write(
                        json.dumps(payload, ensure_ascii=False) + "\n"
                    )

            file_sementara.replace(file_final)

            jumlah_late_batch = sum(
                1 for r in potongan
                if r["simulasi_terlambat"]
            )

            print(
                f"[{nomor + 1}/{total_batch}] "
                f"{nama_file}: {len(potongan)} transaksi, "
                f"{jumlah_late_batch} terlambat"
            )

            if nomor < total_batch - 1:
                time.sleep(args.interval_detik)

        print("\nSIMULATOR SELESAI.")
        print("Total file JSON:", total_batch)
        print("Total transaksi:", len(hasil))

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
