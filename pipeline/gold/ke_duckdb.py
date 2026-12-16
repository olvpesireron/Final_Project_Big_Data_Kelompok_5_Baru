"""P2 fixture generator: all spatial and sales figures are simulated."""
import argparse, csv, os
from pathlib import Path
from collections import defaultdict
from pipeline.gold.keuangan import tiga_skenario

def main():
    import duckdb, h3
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--biaya',default='data/referensi/biaya_usaha_demo.csv')
    p.add_argument('--output',default='data/gold/gold.duckdb')
    a=p.parse_args(); out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists(): raise FileExistsError(f'{out} already exists; choose another output')
    costs=defaultdict(dict)
    with open(a.biaya,encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            k=r['jenis_usaha'].removesuffix(' HP'); c=r['komponen']
            if c in costs[k]: raise ValueError('duplicate cost')
            costs[k][c]=float(r['nilai'])
    assert len(costs)==12 and all(len(v)==11 for v in costs.values())
    tmp=out.with_suffix('.tmp.duckdb')
    if tmp.exists(): raise FileExistsError(tmp)
    db=duckdb.connect(str(tmp))
    try:
        db.execute('CREATE TABLE demo_info AS SELECT true AS is_demo, \'SIMULASI - bukan data OSM atau transaksi nyata\' AS catatan')
        db.execute('CREATE TABLE gold_sel_h3(h3_8 VARCHAR,h3_6 VARCHAR,lat DOUBLE,lon DOUBLE,provinsi VARCHAR,kabupaten VARCHAR,kecamatan VARCHAR,n_bangunan BIGINT,luas_bangunan DOUBLE,panjang_jalan_m DOUBLE)')
        db.execute('CREATE TABLE gold_rekomendasi(h3_8 VARCHAR,h3_6 VARCHAR,kecamatan VARCHAR,kabupaten VARCHAR,jenis_usaha VARCHAR,kategori_minat VARCHAR,skor DOUBLE,n_pesaing_sekitar BIGINT,n_bangunan_sekitar BIGINT,modal_awal BIGINT,biaya_tetap DOUBLE,harga DOUBLE,biaya_var DOUBLE,q_realistis DOUBLE,bep_unit DOUBLE,laba_pesimis DOUBLE,laba_realistis DOUBLE,laba_optimis DOUBLE,balik_modal_pesimis DOUBLE,balik_modal_realistis DOUBLE,balik_modal_optimis DOUBLE)')
        db.execute('CREATE TABLE demo_fakta(h3_8 VARCHAR,jenis_usaha VARCHAR,n_pesaing BIGINT,omzet DOUBLE,n_trx BIGINT)')
        for i,(lat,lon) in enumerate([(-6.9147,107.6098),(-6.9300,107.6200),(-6.9000,107.5950)]):
            cell=h3.latlng_to_cell(lat,lon,8); parent=h3.cell_to_parent(cell,6); lat,lon=h3.cell_to_latlng(cell); kec=f'Wilayah demo {i+1}'; n=100+i*50
            db.execute('INSERT INTO gold_sel_h3 VALUES (?,?,?,?,?,?,?,?,?,?)',[cell,parent,lat,lon,'Jawa Barat','Kota Bandung',kec,n,n*80,1000+i*200])
            for j,(jenis,v) in enumerate(costs.items()):
                modal=sum(x for k,x in v.items() if k.startswith('modal_')); tetap=sum(x for k,x in v.items() if k.startswith('biaya_tetap_')); harga=v['harga_jual_rata_rata']; var=v['biaya_variabel_per_unit']; q=900+100*j; pesaing=(i+j)%8+1
                s=tiga_skenario(tetap,harga,var,modal,q); names=['pesimis','realistis','optimis']; minat='kuliner' if jenis in ['Warung makan','Kedai kopi','Toko roti dan kue','Katering'] else 'jasa' if jenis in ['Laundry','Bengkel motor','Fotokopi dan percetakan','Pangkas rambut'] else 'ritel'
                db.execute('INSERT INTO gold_rekomendasi VALUES ('+','.join(['?']*21)+')',[cell,parent,kec,'Kota Bandung',jenis,minat,n/(1+pesaing),pesaing,n,int(modal),tetap,harga,var,q,s['realistis']['bep_unit'],*[s[k]['laba'] for k in names],*[s[k]['balik_modal_bulan'] for k in names]])
                db.execute('INSERT INTO demo_fakta VALUES (?,?,?,?,?)',[cell,jenis,pesaing,harga*q,int(q)])
        db.execute("""CREATE TABLE demo_union AS SELECT f.jenis_usaha,s.provinsi,s.kabupaten,s.kecamatan,'(statis)' AS bulan,f.n_pesaing,0::BIGINT AS n_bangunan,0.0 AS luas_bangunan,0.0 AS omzet,0::BIGINT AS n_trx FROM demo_fakta f JOIN gold_sel_h3 s USING(h3_8) UNION ALL SELECT '(statis)',provinsi,kabupaten,kecamatan,'(statis)',0,n_bangunan,luas_bangunan,0,0 FROM gold_sel_h3 UNION ALL SELECT f.jenis_usaha,s.provinsi,s.kabupaten,s.kecamatan,'2026-12',0,0,0,f.omzet,f.n_trx FROM demo_fakta f JOIN gold_sel_h3 s USING(h3_8)""")
        db.execute("""CREATE TABLE gold_cube_peluang AS WITH c AS (SELECT jenis_usaha,kabupaten,bulan,grouping_id(jenis_usaha,kabupaten,bulan)::INTEGER gid,sum(n_pesaing)::BIGINT p,sum(n_bangunan)::BIGINT b,sum(luas_bangunan) l,sum(omzet) omzet,sum(n_trx)::BIGINT n_trx FROM demo_union GROUP BY CUBE(jenis_usaha,kabupaten,bulan)) SELECT jenis_usaha,kabupaten,bulan,gid,CASE WHEN gid & 1=1 THEN p END n_pesaing,CASE WHEN gid & 5=5 THEN b END n_bangunan,CASE WHEN gid & 5=5 THEN l END luas_bangunan,omzet,n_trx FROM c WHERE jenis_usaha IS DISTINCT FROM '(statis)' AND bulan IS DISTINCT FROM '(statis)'""")
        db.execute("""CREATE TABLE gold_rollup_wilayah AS SELECT provinsi,kabupaten,kecamatan,jenis_usaha,grouping_id(provinsi,kabupaten,kecamatan)::INTEGER gid,sum(n_pesaing)::BIGINT n_pesaing,CASE WHEN grouping(jenis_usaha)=1 THEN sum(n_bangunan)::BIGINT END n_bangunan,CASE WHEN grouping(jenis_usaha)=1 THEN sum(luas_bangunan) END luas_bangunan,sum(omzet) omzet,sum(n_trx)::BIGINT n_trx FROM demo_union GROUP BY GROUPING SETS ((jenis_usaha,provinsi,kabupaten,kecamatan),(jenis_usaha,provinsi,kabupaten),(jenis_usaha,provinsi),(jenis_usaha),(provinsi,kabupaten,kecamatan),(provinsi,kabupaten),(provinsi),()) HAVING jenis_usaha IS DISTINCT FROM '(statis)'""")
        db.execute('DROP TABLE demo_union'); db.execute('DROP TABLE demo_fakta')
    finally: db.close()
    with duckdb.connect(str(tmp),read_only=True) as check:
        assert check.execute('SELECT count(*) FROM gold_rekomendasi').fetchone()[0]==36
        assert check.execute('SELECT n_bangunan FROM gold_cube_peluang WHERE gid=7').fetchone()[0]==450
        assert check.execute('SELECT n_bangunan FROM gold_rollup_wilayah WHERE gid=7 AND jenis_usaha IS NULL').fetchone()[0]==450
    os.replace(tmp,out); print(f'PASS read-only: {out} (36 rekomendasi demo)')
if __name__=='__main__': main()
