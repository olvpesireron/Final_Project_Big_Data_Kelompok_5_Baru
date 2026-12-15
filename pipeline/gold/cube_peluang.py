"""Gold cube dan rollup: fakta independen, tanpa fan-out join."""
import argparse
from pyspark.sql import SparkSession, functions as F

JENIS = ('Warung makan','Kedai kopi','Toko kelontong','Laundry','Bengkel motor','Konter pulsa dan aksesori HP','Fotokopi dan percetakan','Pangkas rambut','Toko roti dan kue','Katering','Toko bangunan','Toko pakaian')
UKURAN = {'n_pesaing':'long','n_bangunan':'long','luas_bangunan':'double','omzet':'double','n_trx':'long'}
S = '(statis)'
W = ['provinsi','kabupaten','kecamatan']

def normalisasi(df):
    for lama, baru in [('h3_res8','h3_8'),('kategori_umkm','jenis_usaha'),('jumlah_usaha','n_pesaing')]:
        if lama in df.columns and baru not in df.columns:
            df = df.withColumnRenamed(lama, baru)
    return df

def fakta(sel, pesaing, omzet):
    sel, pesaing, omzet = map(normalisasi, (sel,pesaing,omzet))
    if sel.filter(F.col('h3_8').isNull()).limit(1).count() or sel.groupBy('h3_8').count().filter('count > 1').limit(1).count():
        raise ValueError('gold_sel_h3 wajib unik dan tidak null')
    wil = sel.select('h3_8', *W)
    def wilayah(df):
        return df.join(wil, 'h3_8', 'left').fillna('(tidak diketahui)', subset=W)
    def jenis(df):
        df = df.withColumn('jenis_usaha', F.when(F.col('jenis_usaha') == 'Konter pulsa dan aksesori', F.lit(JENIS[5])).otherwise(F.col('jenis_usaha')))
        return df.filter(F.col('jenis_usaha').isin(*JENIS))
    p = wilayah(jenis(pesaing).select('h3_8','jenis_usaha','n_pesaing')).withColumn('bulan',F.lit(S))
    b = sel.fillna('(tidak diketahui)',subset=W).withColumn('jenis_usaha',F.lit(S)).withColumn('bulan',F.lit(S))
    o = wilayah(jenis(omzet).select('h3_8','jenis_usaha','bulan','omzet','n_trx'))
    def lengkap(df, milik):
        return df.select(*W,'jenis_usaha','bulan', *[(F.col(u) if u in milik else F.lit(0)).cast(t).alias(u) for u,t in UKURAN.items()])
    return lengkap(p, ['n_pesaing']).unionByName(lengkap(b,['n_bangunan','luas_bangunan'])).unionByName(lengkap(o,['omzet','n_trx']))

def agregat(group):
    return group.agg(F.grouping_id().cast('int').alias('gid'), *[F.sum(u).alias(u) for u in UKURAN])

def build_gold(sel, pesaing, omzet):
    f = fakta(sel,pesaing,omzet)
    cube = agregat(f.cube('jenis_usaha','kabupaten','bulan'))
    for k in ['jenis_usaha','bulan']:
        cube = cube.filter(F.coalesce(F.col(k),F.lit('')) != S)
    semua_bulan = F.col('gid').bitwiseAND(1) == 1
    semua_jenis = F.col('gid').bitwiseAND(4) == 4
    cube = cube.withColumn('n_pesaing',F.when(semua_bulan,F.col('n_pesaing')))
    for u in ['n_bangunan','luas_bangunan']:
        cube = cube.withColumn(u,F.when(semua_bulan & semua_jenis,F.col(u)))
    # Rollup semua jenis dan per jenis melalui cube wilayah, pilih hanya hierarki sah.
    r = agregat(f.cube('jenis_usaha',*W)).filter(F.col('gid').isin(0,1,3,7,8,9,11,15)).filter(F.coalesce(F.col('jenis_usaha'),F.lit('')) != S)
    for u in ['n_bangunan','luas_bangunan']:
        r = r.withColumn(u,F.when(F.col('gid').bitwiseAND(8)==8,F.col(u)))
    r = r.withColumn('gid',F.col('gid').bitwiseAND(7)).select(*W,'jenis_usaha','gid',*UKURAN)
    return cube,r

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['sel','pesaing','omzet','output']:
        p.add_argument('--'+k,required=True)
    a=p.parse_args()
    spark=SparkSession.builder.appName('Gold P2').getOrCreate()
    try:
        cube,rollup=build_gold(*[spark.read.parquet(x) for x in [a.sel,a.pesaing,a.omzet]])
        for name,df in [('gold_cube_peluang',cube),('gold_rollup_wilayah',rollup)]:
            df.write.mode('overwrite').parquet(a.output.rstrip('/')+'/'+name)
    finally:
        spark.stop()

if __name__=='__main__':
    main()
