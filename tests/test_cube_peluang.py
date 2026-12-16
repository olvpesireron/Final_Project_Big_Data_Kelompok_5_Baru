import pytest
pytest.importorskip('pyspark')
from pyspark.sql import SparkSession
from pipeline.gold.cube_peluang import build_gold

@pytest.fixture(scope='module')
def hasil():
    s=SparkSession.builder.master('local[2]').appName('test-gold').config('spark.sql.shuffle.partitions','2').getOrCreate()
    try:
        sel=s.createDataFrame([('a','Jawa Barat','Bandung','A',100,500.0),('b','Jawa Barat','Bandung','B',50,250.0)],'h3_8 string, provinsi string, kabupaten string, kecamatan string, n_bangunan long, luas_bangunan double')
        p=s.createDataFrame([('a','Kedai kopi',2),('a','Laundry',3),('b','Laundry',1)],'h3_res8 string, kategori_umkm string, jumlah_usaha long')
        o=s.createDataFrame([('a','Laundry','2026-12',100000.0,10)],'h3_8 string, jenis_usaha string, bulan string, omzet double, n_trx long')
        c,r=build_gold(sel,p,o)
        yield c.collect(),r.collect()
    finally:
        s.stop()

def test_total_cube(hasil):
    t=next(x for x in hasil[0] if x.gid==7)
    assert (t.n_bangunan,t.n_pesaing,t.luas_bangunan,t.omzet,t.n_trx)==(150,6,750.0,100000.0,10)

def test_dimensi_sah(hasil):
    for x in hasil[0]:
        if x.bulan is not None: assert x.n_pesaing is None
        if x.bulan is not None or x.jenis_usaha is not None: assert x.n_bangunan is None and x.luas_bangunan is None
        assert '(statis)' not in (x.bulan,x.jenis_usaha)

def test_rollup(hasil):
    t=next(x for x in hasil[1] if x.gid==7 and x.jenis_usaha is None)
    assert (t.n_bangunan,t.n_pesaing)==(150,6)
    assert all(x.n_bangunan is None for x in hasil[1] if x.jenis_usaha is not None)
