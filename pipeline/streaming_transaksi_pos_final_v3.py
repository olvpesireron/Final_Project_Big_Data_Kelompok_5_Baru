
from logging import log
from pathlib import Path
import json
from datetime import datetime

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    LongType,
    IntegerType,
    StringType,
    TimestampType,
    BooleanType,
)


# ============================================================
# 1. KONFIGURASI
# ============================================================

INPUT_PATH = "data/landing/pos_final_v3"
UMKM_PATH = "data/bronze/umkm_mitra"

OUTPUT_PATH = "data/silver/streaming_omzet_jam_final_v3"
CHECKPOINT_PATH = "data/checkpoints/streaming_transaksi_pos_final_v3"
LOG_PATH = Path("data/logs/streaming_transaksi_pos_final_v3")


# ============================================================
# 2. SKEMA JSON TRANSAKSI
# ============================================================

schema_transaksi = StructType([
    StructField("id_trx", LongType(), True),
    StructField("id_umkm", IntegerType(), True),
    StructField("waktu_trx", TimestampType(), True),
    StructField("total", LongType(), True),
    StructField("metode_bayar", StringType(), True),
    StructField("h3_8", StringType(), True),
    StructField("jenis_usaha", StringType(), True),
    StructField("simulasi_terlambat", BooleanType(), True),
    StructField("keterlambatan_menit", IntegerType(), True),
    StructField("is_watermark_control", BooleanType(), True),
])


# ============================================================
# 3. MEMBUAT SPARK SESSION
# ============================================================

spark = (
    SparkSession.builder
    .appName("Streaming_Transaksi_POS")
    .master("local[2]")
    .config("spark.driver.memory", "2g")
    .config("spark.sql.session.timeZone", "Asia/Jakarta")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


# ============================================================
# 4. MEMBACA DATA UMKM (STATIC DATA)
# ============================================================

print("\n===== MEMBACA DATA UMKM =====")

df_umkm = (
    spark.read
    .parquet(UMKM_PATH)
    .select(
        F.col("id_umkm"),
        F.col("h3_8").alias("h3_8_umkm"),
        F.col("jenis_usaha").alias("jenis_usaha_umkm"),
    )
)

print("Jumlah data UMKM:", df_umkm.count())


# ============================================================
# 5. MEMBACA TRANSAKSI SECARA STREAMING
# ============================================================

print("\n===== MEMULAI PEMBACAAN STREAMING =====")

df_stream = (
    spark.readStream
    .format("json")
    .schema(schema_transaksi)
    .option("maxFilesPerTrigger", 1)
    .load(INPUT_PATH)
)

# ============================================================
# 6. WATERMARK DAN FILTER TRANSAKSI
# ============================================================

df_watermarked = (
    df_stream
    .withWatermark("waktu_trx", "2 hours")
)

df_valid = (
    df_watermarked
    .filter(
        F.col("waktu_trx").isNotNull()
        &
        (
            F.coalesce(
                F.col("is_watermark_control"),
                F.lit(False)
            )
            |
            (
                (F.col("total") > 0)
                & F.col("id_umkm").isNotNull()
            )
        )
    )
)


# ============================================================
# 7. JOIN TRANSAKSI DENGAN DATA UMKM
# ============================================================

df_join = (
    df_valid.alias("t")
    .join(
        df_umkm.alias("u"),
        on=F.col("t.id_umkm") == F.col("u.id_umkm"),
        how="inner",
    )
    .select(
        F.col("t.id_trx"),
        F.col("t.id_umkm"),
        F.col("t.waktu_trx"),
        F.col("t.total"),
        F.col("t.is_watermark_control"),
        F.col("u.h3_8_umkm").alias("h3_8"),
        F.col("u.jenis_usaha_umkm").alias("jenis_usaha"),
    )
    .filter(
        F.col("h3_8").isNotNull()
        & F.col("jenis_usaha").isNotNull()
    )
)


# ============================================================
# 8. AGREGASI OMZET PER 1 JAM, H3, DAN JENIS USAHA
# ============================================================

df_agregat = (
    df_join
    .groupBy(
        F.window(F.col("waktu_trx"), "1 hour"),
        F.col("h3_8"),
        F.col("jenis_usaha"),
    )
    .agg(
        F.sum(
            F.when(
                ~F.coalesce(
                    F.col("is_watermark_control"),
                    F.lit(False)
                ),
                1
            ).otherwise(0)
        ).cast("long").alias("jumlah_transaksi"),

        F.sum("total").alias("omzet"),
    )
)


# ============================================================
# 9. FOREACHBATCH: MENYIMPAN HASIL DAN LOG
# ============================================================

def simpan_microbatch(batch_df, batch_id):

    batch_df.persist()

    try:
        df_hasil = batch_df.filter(
            F.col("jumlah_transaksi") > 0
        )

        jumlah_baris = df_hasil.count()

        print("\n===== HASIL MICRO-BATCH =====")
        print("Batch ID:", batch_id)
        print("Jumlah baris agregasi:", jumlah_baris)

        if jumlah_baris > 0:
            folder_batch = (
                f"{OUTPUT_PATH}/batch_id={batch_id:08d}"
            )

            (
                df_hasil.write
                .mode("overwrite")
                .parquet(folder_batch)
            )

            print("Hasil disimpan:", folder_batch)
        else:
            print("Tidak ada hasil agregasi pada batch ini.")

        log = {
            "batch_id": batch_id,
            "jumlah_baris": jumlah_baris,
            "waktu_proses": datetime.now().isoformat(),
        }

        # Pastikan folder log tersedia setiap kali micro-batch berjalan
        LOG_PATH.mkdir(parents=True, exist_ok=True)

        log_file = LOG_PATH / f"batch_{batch_id:08d}.json"

        log_file.write_text(
            json.dumps(log, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        print("Gagal memproses batch", batch_id, ":", exc)
        raise
    finally:
        batch_df.unpersist()

# ============================================================
# 10. MENJALANKAN STREAMING
# ============================================================

query = (
    df_agregat.writeStream
    .outputMode("append")
    .foreachBatch(simpan_microbatch)
    .option("checkpointLocation", CHECKPOINT_PATH)
    .trigger(processingTime="2 seconds")
    .start()
)

print("\n===== STREAMING AKTIF =====")
print("Input      :", INPUT_PATH)
print("Output     :", OUTPUT_PATH)
print("Checkpoint :", CHECKPOINT_PATH)
print("Watermark  : 2 hours")
print("Window     : 1 hour")
print("Tekan CTRL+C untuk menghentikan streaming.\n")

query.awaitTermination()
