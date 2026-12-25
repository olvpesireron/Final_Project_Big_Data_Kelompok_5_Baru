# Dokumentasi Generator Data Sintetis UMKM

## 1. Tujuan
Generator data sintetis dibuat untuk menghasilkan data UMKM mitra berdasarkan lokasi geografis dari OpenStreetMap wilayah studi Bandung.

## 2. Sumber Data
- Sumber: OpenStreetMap (OSM)
- Wilayah studi: Bandung
- Data yang digunakan: bangunan (`bangunan.geojsonseq`)
- Format keluaran: Parquet

## 3. Metode Pembangkitan UMKM
1. Membaca data bangunan OSM menggunakan PySpark.
2. Mengambil titik tengah bangunan menggunakan centroid.
3. Menghitung indeks geografis H3 resolusi 8.
4. Memilih lokasi bangunan secara acak.
5. Membuat atribut UMKM berupa ID, nama, jenis usaha, tanggal buka, dan modal awal.
6. Menyisipkan sekitar 1% data kotor untuk pengujian kualitas data.

## 4. Konfigurasi Generator UMKM
- Jumlah UMKM: 500
- Random seed: 42
- Resolusi H3: 8
- Jumlah jenis usaha: 12

## 5. Hasil Generator UMKM
- Jumlah UMKM: 500
- Jumlah data kotor: 3
- Jumlah modal negatif: 3
- Lokasi penyimpanan: `data/bronze/umkm_mitra`
- Label data kotor: `data/label/kotor.parquet`

## 6. Kesimpulan Generator UMKM
Generator berhasil dijalankan menggunakan PySpark dengan memanfaatkan data bangunan OpenStreetMap Bandung sebagai dasar penentuan lokasi UMKM sintetis.

---

## 7. Dokumentasi Generator Transaksi Sintetis

### 7.1 Tujuan
Generator transaksi sintetis digunakan untuk menghasilkan data transaksi POS dan detail item transaksi UMKM sebagai simulasi aktivitas penjualan. Data juga disiapkan untuk pengujian proses pembersihan data dan analisis keranjang belanja menggunakan FP-Growth.

### 7.2 Konfigurasi
- Jumlah transaksi: 10.000
- Jumlah UMKM sumber: 500
- Jumlah kategori usaha: 12
- Random seed: 42
- Jumlah hari: 30
- Tanggal awal: 2026-11-26
- Tanggal akhir: 2026-12-25
- Setiap UMKM memperoleh 20 transaksi.

### 7.3 Dataset yang Dihasilkan

| Dataset | Jumlah Data |
|---|---:|
| `transaksi_pos` | 10.000 transaksi |
| `item_transaksi` | 24.702 baris |
| `kotor_transaksi` | 93 baris |

### 7.4 Pola Pembangkitan Transaksi
1. Transaksi dibangkitkan berdasarkan 500 UMKM yang tersedia pada dataset Bronze.
2. Setiap transaksi mempertahankan relasi dengan `id_umkm`, `h3_8`, dan `jenis_usaha`.
3. Waktu transaksi dibangkitkan dengan mempertimbangkan karakteristik jam operasional kategori usaha.
4. Metode pembayaran terdiri dari Tunai, QRIS, dan Transfer.
5. Tanggal transaksi dibangkitkan secara acak dalam rentang 30 hari yang ditentukan.
6. Keranjang belanja memiliki variasi 1 sampai 4 item.
7. Produk dipilih secara acak dari katalog sesuai kategori usaha.
8. Pasangan produk tertentu diberi peluang lebih tinggi untuk muncul bersama, tetapi tidak diwajibkan selalu muncul bersama.

### 7.5 Variasi Keranjang Belanja

| Jumlah item per transaksi | Jumlah transaksi |
|---:|---:|
| 1 | 1.002 |
| 2 | 3.969 |
| 3 | 4.354 |
| 4 | 675 |

Pola ini menghasilkan variasi keranjang belanja untuk mendukung pengujian asosiasi produk.

### 7.6 Pasangan Produk untuk Pengujian Asosiasi

Setiap kategori usaha memiliki pasangan produk yang dirancang lebih sering muncul bersama, antara lain:
- Kedai kopi: Kopi susu dan Roti bakar.
- Warung makan: Nasi putih dan Ayam goreng.
- Toko roti dan kue: Donat dan Roti cokelat.
- Laundry: Cuci pakaian dan Setrika.
- Bengkel motor: Oli motor dan Jasa servis.
- Pangkas rambut: Potong rambut dan Cuci rambut.
- Toko kelontong: Air mineral dan Mi instan.
- Konter pulsa dan aksesori HP: Pulsa dan Paket data.
- Fotokopi dan percetakan: Fotokopi dan Cetak dokumen.
- Katering: Paket nasi dan Lauk.
- Toko bangunan: Semen dan Paku.
- Toko pakaian: Kaos dan Celana.

Hasil pengujian awal menunjukkan seluruh 12 pasangan memiliki lift di atas 1. Nilai lift berada pada rentang 1,0091 sampai 1,0492. Nilai ini merupakan hasil pemeriksaan awal pada dataset, bukan jaminan bahwa seluruh aturan akan lolos ambang minimum support dan confidence pada proses FP-Growth.

### 7.7 Penyisipan Data Kotor
Data kotor disisipkan untuk menguji proses pembersihan dan validasi data pada tahap Silver.

Jenis data kotor:
- Transaksi dengan nilai `total` negatif.

Jumlah transaksi kotor yang dihasilkan sebanyak 93 baris dan dicatat pada dataset label `kotor_transaksi`.

### 7.8 Hasil Validasi Dataset
Hasil audit dataset transaksi sintetis menunjukkan:
- Tidak ditemukan ID transaksi duplikat.
- Tidak ditemukan ID item duplikat.
- Tidak ditemukan item tanpa transaksi.
- Tidak ditemukan ketidaksesuaian antara total transaksi dan jumlah subtotal item.
- Tidak ditemukan relasi transaksi ke UMKM yang tidak valid.
- Tidak ditemukan ketidaksesuaian `h3_8` dan `jenis_usaha` terhadap data UMKM.
- Tidak ditemukan ketidaksesuaian `id_umkm` antara item dan transaksi.
- Tidak ditemukan nilai null pada kolom wajib yang diperiksa.
- Seluruh 500 UMKM memiliki transaksi, masing-masing 20 transaksi.

### 7.9 Lokasi Penyimpanan
- `data/bronze/transaksi_pos`
- `data/bronze/item_transaksi`
- `data/label/kotor_transaksi`

### 7.10 Kesimpulan Generator Transaksi
Generator transaksi sintetis berhasil menghasilkan 10.000 transaksi POS dan 24.702 detail item transaksi untuk periode 26 November sampai 25 Desember 2026.

Dataset memiliki variasi produk dan jumlah item per keranjang, serta pasangan produk yang lebih sering muncul bersama. Hasil audit menunjukkan konsistensi jumlah data, integritas ID, relasi UMKM, dan kesesuaian total transaksi dengan subtotal item.

Dataset ini disiapkan sebagai sumber data untuk proses pengolahan Bronze ke Silver dan pengujian analisis asosiasi menggunakan FP-Growth.
