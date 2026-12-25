# BUKTI PROGRES W1 – DATA PLATFORM ENGINEER

## 1. Informasi Pengerjaan

| Komponen | Keterangan |
|---|---|
| Role | Developer 1 – Data Platform Engineer |
| Branch | `feature/r1-ingest` |
| Wilayah studi Lite | Kota Bandung, Jawa Barat |
| OSM Tool | osmium-tool |
| Versi osmium | 1.16.0 |
| Status | Selesai – W1 |

## 2. Checklist Pengerjaan

| No. | Pekerjaan | Bukti di Repository |
|---|---|---|
| 1 | Repositori, branch, dan wilayah studi lite/full ditetapkan | Branch `feature/r1-ingest` dan bagian Wilayah Studi pada `README.md` |
| 2 | osmium-tool terpasang dan ekstrak OSM lite dibuat | `pipeline/osm_ingest.sh`, `lite.osm.pbf`, dan dokumentasi hasil ekstraksi |
| 3 | Ekspor usaha, bangunan, jalan, dan batas ke GeoJSONSeq | Skrip ingest dan dokumentasi hasil ekspor |
| 4 | Generator `umkm_mitra` berjalan pada wilayah Lite | `pipeline/sintetis.py` dan dokumentasi hasil pengujian |
| 5 | Draf kontrak Silver tersedia | `docs/kontrak_silver.md` |

## 3. Hasil Pengujian

### A. Ekstraksi OpenStreetMap
- Wilayah: Kota Bandung, Jawa Barat.
- Versi osmium: 1.16.0.
- Hasil ekspor: usaha, bangunan, jalan, dan batas.
- Total objek pada empat file GeoJSONSeq: 897.418 baris.
| File hasil | Jumlah baris|
|---|---|
| usaha.geojsonseq |	13.588 |
| bangunan.geojsonseq |	819.805 |
| jalan.geojsonseq |	63.585 |
| batas.geojsonseq |	440 |
| Total |	897.418|

### B. Generator UMKM
- Tabel: `umkm_mitra`.
- Jumlah data pengujian: 500 baris.
- Format penyimpanan: Parquet.
- Lokasi hasil: `data/bronze/umkm_mitra`.

### C. Generator Transaksi
- Tabel: `transaksi_pos`.
- Jumlah data pengujian: 10.000 transaksi.
- Tabel detail: `item_transaksi`.
- Jumlah data detail: 25.113 baris.
- Data kotor transaksi: 93 baris.

## 4. Lokasi Kode dan Dokumentasi
- `pipeline/osm_ingest.sh`
- `pipeline/sintetis.py`
- `pipeline/transaksi_sintetis.py`
- `docs/kontrak_silver.md`
- `README.md`

## 5. Catatan
Data yang digunakan pada tahap ini merupakan pengujian awal dengan wilayah studi Lite, yaitu Kota Bandung. Jumlah data sintetis masih berupa data pengujian dan akan dikembangkan sesuai target pada tahap pengerjaan berikutnya.

Data mentah berukuran besar tidak seluruhnya disimpan langsung di GitHub. Proses pembentukan data didokumentasikan melalui skrip ingest dan informasi hasil pengujian.

---

## Catatan Pembaruan Dataset (25 Desember 2026)

Dataset transaksi POS dan detail item transaksi telah diperbarui
pada 25 Desember 2026 untuk mendukung kebutuhan analisis
Market Basket Analysis menggunakan FP-Growth.

Statistik dataset terbaru:
- Jumlah transaksi: 10.000 transaksi.
- Jumlah detail item: 24.702 baris.
- Periode transaksi: 26 November–25 Desember 2026.
- Jumlah label data kotor: 93 baris.

Angka 25.113 baris detail item pada bagian bukti pengujian
sebelumnya tetap dipertahankan sebagai catatan historis
dataset sebelum pembaruan.

Dokumentasi dataset terbaru:
- `docs/hasil_generator.md`
