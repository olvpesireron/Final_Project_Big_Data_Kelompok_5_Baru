import argparse
import json
import random
import shutil
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, LongType, IntegerType,
    StringType, TimestampType
)


KATALOG = {
    "Kedai kopi": {
        "produk": [
            ("Kopi susu", 15000, 5),
            ("Roti bakar", 12000, 5),
            ("Pisang goreng", 8000, 3),
            ("Roti keju", 12000, 2),
            ("Es teh", 7000, 2),
        ],
        "pasangan": ("Kopi susu", "Roti bakar"),
    },
    "Warung makan": {
        "produk": [
            ("Nasi putih", 5000, 5),
            ("Ayam goreng", 12000, 5),
            ("Es teh", 5000, 3),
            ("Makanan ringan", 5000, 2),
            ("Minuman", 6000, 2),
        ],
        "pasangan": ("Nasi putih", "Ayam goreng"),
    },
    "Toko roti dan kue": {
        "produk": [
            ("Roti cokelat", 10000, 5),
            ("Donat", 8000, 5),
            ("Roti keju", 12000, 4),
            ("Roti bakar", 12000, 2),
        ],
        "pasangan": ("Donat", "Roti cokelat"),
    },
    "Laundry": {
        "produk": [
            ("Cuci pakaian", 15000, 5),
            ("Setrika", 10000, 5),
            ("Cuci express", 20000, 3),
        ],
        "pasangan": ("Cuci pakaian", "Setrika"),
    },
    "Bengkel motor": {
        "produk": [
            ("Oli motor", 55000, 5),
            ("Jasa servis", 35000, 5),
            ("Busi", 20000, 3),
        ],
        "pasangan": ("Oli motor", "Jasa servis"),
    },
    "Pangkas rambut": {
        "produk": [
            ("Potong rambut", 15000, 5),
            ("Cuci rambut", 10000, 5),
            ("Pomade", 25000, 3),
        ],
        "pasangan": ("Potong rambut", "Cuci rambut"),
    },
    "Toko kelontong": {
        "produk": [
            ("Air mineral", 5000, 5),
            ("Mi instan", 3500, 5),
            ("Makanan ringan", 5000, 4),
            ("Minuman", 6000, 3),
        ],
        "pasangan": ("Air mineral", "Mi instan"),
    },
    "Konter pulsa dan aksesori HP": {
        "produk": [
            ("Pulsa", 20000, 5),
            ("Paket data", 30000, 5),
            ("Kabel charger", 25000, 3),
            ("Aksesori", 15000, 3),
        ],
        "pasangan": ("Pulsa", "Paket data"),
    },
    "Fotokopi dan percetakan": {
        "produk": [
            ("Fotokopi", 500, 5),
            ("Cetak dokumen", 1000, 5),
            ("Jilid dokumen", 5000, 3),
        ],
        "pasangan": ("Fotokopi", "Cetak dokumen"),
    },
    "Katering": {
        "produk": [
            ("Paket nasi", 20000, 5),
            ("Lauk", 10000, 5),
            ("Minuman", 5000, 3),
        ],
        "pasangan": ("Paket nasi", "Lauk"),
    },
    "Toko bangunan": {
        "produk": [
            ("Semen", 65000, 5),
            ("Paku", 15000, 5),
            ("Cat", 50000, 3),
        ],
        "pasangan": ("Semen", "Paku"),
    },
    "Toko pakaian": {
        "produk": [
            ("Kaos", 50000, 5),
            ("Celana", 85000, 5),
            ("Aksesori", 15000, 3),
        ],
        "pasangan": ("Kaos", "Celana"),
    },
}


SCHEMA_TRANSAKSI = StructType([
    StructField("id_trx", LongType(), False),
    StructField("id_umkm", IntegerType(), False),
    StructField("waktu_trx", TimestampType(), False),
    StructField("total", LongType(), False),
    StructField("metode_bayar", StringType(), False),
    StructField("h3_8", StringType(), True),
    StructField("jenis_usaha", StringType(), False),
])

SCHEMA_ITEM = StructType([
    StructField("id_item", LongType(), False),
    StructField("id_trx", LongType(), False),
    StructField("id_umkm", IntegerType(), False),
    StructField("produk", StringType(), False),
    StructField("qty", IntegerType(), False),
    StructField("harga_satuan", LongType(), False),
    StructField("subtotal", LongType(), False),
])

SCHEMA_LABEL = StructType([
    StructField("nama_tabel", StringType(), False),
    StructField("id_baris", StringType(), False),
    StructField("alasan", StringType(), False),
    StructField("payload", StringType(), False),
])


def buat_waktu(rng, kategori, tanggal):
    if kategori == "Kedai kopi":
        p = rng.random()
        if p < 0.45:
            jam = rng.randint(6, 10)
        elif p < 0.80:
            jam = rng.randint(16, 21)
        else:
            jam = rng.randint(11, 15)
    elif kategori == "Warung makan":
        if rng.random() < 0.60:
            jam = rng.randint(11, 14)
        else:
            jam = rng.choice(list(range(7, 11)) + list(range(15, 21)))
    elif kategori == "Laundry":
        jam = rng.randint(7, 18)
    elif kategori == "Bengkel motor":
        jam = rng.randint(8, 17)
    else:
        jam = rng.randint(8, 19)

    return datetime.combine(
        tanggal,
        time(jam, rng.randint(0, 59), rng.randint(0, 59))
    )


def buat_keranjang(rng, kategori):
    data = KATALOG[kategori]
    katalog = data["produk"]
    pasangan = data["pasangan"]

    ukuran = rng.choices(
        population=[1, 2, 3, 4],
        weights=[10, 40, 35, 15],
        k=1
    )[0]

    # Ukuran keranjang tidak boleh melebihi jumlah produk unik.
    ukuran = min(ukuran, len(katalog))

    terpilih = []

    # Pasangan utama lebih sering muncul bersama, tetapi tidak selalu.
    if ukuran >= 2 and rng.random() < 0.55:
        terpilih.extend(pasangan)

    while len(terpilih) < ukuran:
        nama, harga, bobot = rng.choices(
            katalog,
            weights=[item[2] for item in katalog],
            k=1
        )[0]

        if nama not in terpilih:
            terpilih.append(nama)

    hasil = []
    lookup = {nama: harga for nama, harga, _ in katalog}

    for nama in terpilih:
        harga = lookup[nama]
        qty = rng.choices([1, 2, 3], weights=[75, 20, 5], k=1)[0]
        subtotal = qty * harga
        hasil.append((nama, qty, harga, subtotal))

    return hasil


def main():
    parser = argparse.ArgumentParser(
        description="Generator transaksi POS sintetis"
    )
    parser.add_argument("--jumlah-transaksi", type=int, default=10000)
    parser.add_argument("--jumlah-hari", type=int, default=30)
    parser.add_argument("--tanggal-akhir", type=str, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output-root",
        type=str,
        default="data/staging_transaksi_sintetis_20261225"
    )
    args = parser.parse_args()

    if args.jumlah_transaksi <= 0 or args.jumlah_hari <= 0:
        raise ValueError("Jumlah transaksi dan jumlah hari harus lebih dari 0.")

    hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    tanggal_akhir = (
        date.fromisoformat(args.tanggal_akhir)
        if args.tanggal_akhir
        else hari_ini
    )

    if tanggal_akhir > hari_ini:
        raise ValueError(
            f"Tanggal akhir {tanggal_akhir} melewati tanggal hari ini {hari_ini}."
        )

    tanggal_awal = tanggal_akhir - timedelta(days=args.jumlah_hari - 1)

    output_root = Path(args.output_root)
    if output_root.exists():
        raise FileExistsError(
            f"Folder staging sudah ada: {output_root}. "
            "Jangan ditimpa sebelum isinya diperiksa."
        )

    print("===== KONFIGURASI GENERATOR =====")
    print(f"Jumlah transaksi : {args.jumlah_transaksi}")
    print(f"Jumlah hari      : {args.jumlah_hari}")
    print(f"Tanggal awal     : {tanggal_awal}")
    print(f"Tanggal akhir    : {tanggal_akhir}")
    print(f"Seed             : {args.seed}")
    print(f"Output staging   : {output_root}")

    spark = (
        SparkSession.builder
        .appName("GeneratorTransaksiSintetis")
        .master("local[2]")
        .config("spark.sql.session.timeZone", "Asia/Jakarta")
        .config("spark.driver.memory", "2g")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    try:
        path_umkm = "data/bronze/umkm_mitra"
        umkm = (
            spark.read.parquet(path_umkm)
            .select("id_umkm", "h3_8", "jenis_usaha")
            .orderBy("id_umkm")
            .collect()
        )

        if len(umkm) != 500:
            raise ValueError(
                f"Jumlah UMKM yang tersedia {len(umkm)}, seharusnya 500."
            )

        for row in umkm:
            if row["jenis_usaha"] not in KATALOG:
                raise ValueError(
                    f"Kategori UMKM tidak tersedia di katalog: {row['jenis_usaha']}"
                )

        print(f"Jumlah UMKM tersedia: {len(umkm)}")

        # Pertahankan aturan transaksi kotor lama agar jumlahnya konsisten.
        dirty_rows = (
            spark.range(1, args.jumlah_transaksi + 1)
            .withColumnRenamed("id", "id_trx")
            .filter(F.pmod(F.xxhash64("id_trx"), F.lit(100)) == 0)
            .select("id_trx")
            .collect()
        )
        dirty_ids = {int(row["id_trx"]) for row in dirty_rows}
        print(f"Target transaksi kotor: {len(dirty_ids)}")

        transaksi_rows = []
        item_rows = []
        label_rows = []

        metode_bayar = ["Tunai", "QRIS", "Transfer"]
        bobot_bayar = [60, 30, 10]

        for id_trx in range(1, args.jumlah_transaksi + 1):
            rng = random.Random(args.seed + id_trx * 7919)

            # Menjaga pola penempatan UMKM berdasarkan id transaksi.
            data_umkm = umkm[id_trx % len(umkm)]
            id_umkm = int(data_umkm["id_umkm"])
            h3_8 = data_umkm["h3_8"]
            kategori = data_umkm["jenis_usaha"]

            offset_hari = rng.randint(0, args.jumlah_hari - 1)
            tanggal = tanggal_awal + timedelta(days=offset_hari)
            waktu_trx = buat_waktu(rng, kategori, tanggal)

            metode = rng.choices(
                metode_bayar, weights=bobot_bayar, k=1
            )[0]

            keranjang = buat_keranjang(rng, kategori)
            total_asli = sum(item[3] for item in keranjang)

            is_kotor = id_trx in dirty_ids
            total = -total_asli if is_kotor else total_asli

            transaksi_rows.append((
                id_trx,
                id_umkm,
                waktu_trx,
                total,
                metode,
                h3_8,
                kategori,
            ))

            for nomor_item, (produk, qty, harga, subtotal) in enumerate(keranjang):
                id_item = id_trx * 10 + nomor_item + 1
                item_rows.append((
                    id_item,
                    id_trx,
                    id_umkm,
                    produk,
                    qty,
                    harga,
                    subtotal,
                ))

            if is_kotor:
                payload = {
                    "id_trx": id_trx,
                    "id_umkm": id_umkm,
                    "waktu_trx": waktu_trx.isoformat(sep=" "),
                    "total": total,
                    "metode_bayar": metode,
                }
                label_rows.append((
                    "transaksi_pos",
                    str(id_trx),
                    "total_transaksi_negatif",
                    json.dumps(payload, ensure_ascii=False),
                ))

        print(f"Baris transaksi dibuat : {len(transaksi_rows)}")
        print(f"Baris item dibuat      : {len(item_rows)}")
        print(f"Baris label kotor      : {len(label_rows)}")

        df_transaksi = spark.createDataFrame(
            transaksi_rows, schema=SCHEMA_TRANSAKSI
        )
        df_item = spark.createDataFrame(
            item_rows, schema=SCHEMA_ITEM
        )
        df_label = spark.createDataFrame(
            label_rows, schema=SCHEMA_LABEL
        )

        path_transaksi = str(output_root / "transaksi_pos")
        path_item = str(output_root / "item_transaksi")
        path_label = str(output_root / "kotor_transaksi")

        df_transaksi.coalesce(2).write.mode("errorifexists").parquet(
            path_transaksi
        )
        print("Selesai menulis transaksi_pos.")

        df_item.coalesce(2).write.mode("errorifexists").parquet(
            path_item
        )
        print("Selesai menulis item_transaksi.")

        df_label.coalesce(1).write.mode("errorifexists").parquet(
            path_label
        )
        print("Selesai menulis kotor_transaksi.")

        print("\n===== GENERATOR SELESAI =====")
        print(f"Hasil tersimpan di: {output_root}")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
