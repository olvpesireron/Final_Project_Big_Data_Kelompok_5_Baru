import argparse
from pyspark.sql import SparkSession, functions as F
import config as C
from geo_utils import baca_geojsonseq, titik_tengah, ke_h3_8

def u01(*cols, salt):
    """Angka seragam 0..1 yang deterministik (tidak bergantung partisi)."""
    h = F.xxhash64(F.lit(C.SEED), F.lit(salt), *cols)
    return F.pmod(h, F.lit(1_000_000)) / 1_000_000.0

def sel_bangunan(spark):
    b = baca_geojsonseq(spark, "data/landing/osm/bangunan.geojsonseq")
    b = b.withColumn("c", titik_tengah("geom")).where("c.lat is not null")
    b = b.withColumn("h3_8", ke_h3_8(F.col("c.lat"), F.col("c.lon")))
    return b.groupBy("h3_8").agg(F.count("*").alias("n_bangunan"))   # agregat kecil

def buat_umkm_mitra(spark, profil):
    n_total = C.N_UMKM[profil]
    sel = sel_bangunan(spark).cache()
    total_b = sel.agg(F.sum("n_bangunan")).first()[0]

    # 1) jumlah UMKM per sel, proporsional bangunan (sisa pecahan diundi deterministik)
    ekspektasi = F.col("n_bangunan") * F.lit(n_total / total_b)
    n_sel = (sel
        .withColumn("n", F.floor(ekspektasi)
                         + F.when(u01("h3_8", salt="sisa") < (ekspektasi - F.floor(ekspektasi)), 1).otherwise(0))
        .where("n > 0"))
    umkm = (n_sel
        .select("h3_8", F.explode(F.sequence(F.lit(1), F.col("n"))).alias("k"))
        .withColumn("id_umkm", F.concat_ws("-", F.lit("U"), "h3_8", F.col("k"))))

    # 2) jenis usaha menurut bobot (rantai when dibangun dari config)
    jenis = list(C.JENIS_USAHA.items())
    tot = sum(v["bobot"] for _, v in jenis)
    u = u01("id_umkm", salt="jenis")
    ekspr, kum = None, 0.0
    for nama, v in jenis:
        kum += v["bobot"] / tot
        ekspr = F.when(u < kum, nama) if ekspr is None else ekspr.when(u < kum, nama)
    umkm = umkm.withColumn("jenis_usaha", ekspr.otherwise(jenis[-1][0]))

    # 3) modal awal dalam rentang jenisnya, dibulatkan ke Rp100.000
    modal = None
    for nama, v in jenis:
        lo, hi = v["modal"]
        rumus = F.round((F.lit(lo) + u01("id_umkm", salt="modal") * (hi - lo)) / 100_000) * 100_000
        modal = F.when(F.col("jenis_usaha") == nama, rumus) if modal is None \
                else modal.when(F.col("jenis_usaha") == nama, rumus)
    umkm = umkm.withColumn("modal_awal", modal.cast("long"))

    # 4) tanggal buka acak antara TGL_BUKA_MIN dan TGL_BUKA_MAX
    hari = F.datediff(F.lit(C.TGL_BUKA_MAX), F.lit(C.TGL_BUKA_MIN))
    umkm = umkm.withColumn(
        "tgl_buka",
        F.date_add(F.lit(C.TGL_BUKA_MIN).cast("date"), (u01("id_umkm", salt="tgl") * hari).cast("int")))

    return umkm.select("id_umkm", "jenis_usaha", F.col("h3_8").alias("h3"), "tgl_buka", "modal_awal")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="lite", choices=["lite", "full"])
    a = ap.parse_args()
    spark = SparkSession.builder.master("local[*]").appName("sintetis").getOrCreate()
    df = buat_umkm_mitra(spark, a.profile)
    df.write.mode("overwrite").parquet("data/bronze/umkm_mitra")
    print("jumlah umkm_mitra:", spark.read.parquet("data/bronze/umkm_mitra").count())
