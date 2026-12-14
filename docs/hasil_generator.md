# Dokumentasi Generator Data Sintetis UMKM

## 1. Tujuan
Generator data sintetis dibuat untuk menghasilkan data UMKM mitra berdasarkan lokasi geografis dari OpenStreetMap wilayah studi Bandung.

## 2. Sumber Data
- Sumber: OpenStreetMap (OSM)
- Wilayah studi: Bandung
- Data yang digunakan: bangunan (`bangunan.geojsonseq`)
- Format keluaran: Parquet

## 3. Metode Pembangkitan
1. Membaca data bangunan OSM menggunakan PySpark.
2. Mengambil titik tengah bangunan menggunakan centroid.
3. Menghitung indeks geografis H3 resolusi 8.
4. Memilih lokasi bangunan secara acak.
5. Membuat atribut UMKM berupa ID, nama, jenis usaha, tanggal buka, dan modal awal.
6. Menyisipkan sekitar 1% data kotor untuk pengujian kualitas data.

## 4. Konfigurasi
- Jumlah UMKM yang dihasilkan: 500
- Random seed: 42
- Resolusi H3: 8
- Jumlah jenis usaha: 12

## 5. Hasil Eksekusi
- Jumlah UMKM: 500
- Jumlah data kotor: 3
- Jumlah modal negatif: 3
- Lokasi penyimpanan: `data/bronze/umkm_mitra`
- Label data kotor: `data/label/kotor.parquet`

## 6. Kesimpulan
Generator berhasil dijalankan menggunakan PySpark dengan memanfaatkan data bangunan OpenStreetMap Bandung sebagai dasar penentuan lokasi UMKM sintetis.

## 7. Dokumentasi Generator Transaksi Sintetis

### 7.1 Tujuan
Generator transaksi sintetis digunakan untuk menghasilkan data transaksi POS dan detail item transaksi UMKM sebagai simulasi aktivitas penjualan.

### 7.2 Dataset yang Dihasilkan

| Dataset | Jumlah Data |
|---|---:|
| `transaksi_pos` | 10.000 transaksi |
| `item_transaksi` | 25.113 baris |
| Data kotor transaksi | 93 baris |

### 7.3 Pola Pembangkitan
Generator membentuk transaksi dengan mempertimbangkan jenis usaha dan pola waktu transaksi. Contohnya, kedai kopi memiliki kecenderungan aktivitas pada pagi dan sore hingga malam, sedangkan warung makan memiliki aktivitas yang lebih tinggi pada jam makan siang.

Generator juga membentuk pola keranjang belanja, misalnya pembelian kopi susu bersama roti bakar.

### 7.4 Penyisipan Data Kotor
Data kotor disisipkan untuk menguji proses pembersihan dan validasi data pada tahap Silver.

Contoh data kotor yang dihasilkan adalah transaksi dengan nilai total negatif.

### 7.5 Lokasi Penyimpanan
- `data/bronze/transaksi_pos`
- `data/bronze/item_transaksi`
- `data/label/kotor_transaksi`

### 7.6 Kesimpulan
Generator transaksi berhasil menghasilkan 10.000 transaksi POS dan 25.113 detail item transaksi. Data tersebut digunakan sebagai data pengujian awal untuk proses pengolahan dan pembersihan data pada tahap berikutnya.