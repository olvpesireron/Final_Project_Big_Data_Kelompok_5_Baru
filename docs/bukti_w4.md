
# Bukti Week 4 – Full Profile, Spark Cluster, dan Optimasi

## 1. Tujuan Week 4

Kegiatan Week 4 berfokus pada implementasi dan pengujian pemrosesan data OSM Full menggunakan Apache Spark Standalone Cluster.

Target kegiatan:
1. Menyiapkan Spark Standalone Cluster menggunakan Docker.
2. Memastikan dependensi H3 dan Shapely tersedia pada seluruh container Spark.
3. Menyiapkan dan memproses data OSM Full dari tiga provinsi.
4. Membandingkan waktu eksekusi Spark lokal dan Spark Cluster.
5. Melakukan pengukuran optimasi konfigurasi pemrosesan data.

## 2. Lingkungan Pengujian

### 2.1 Perangkat Lunak

| Komponen | Versi/Konfigurasi |
|---|---|
| Sistem operasi | Windows + WSL2 Ubuntu 24.04 |
| Apache Spark | 4.3.0 |
| Java | 21.0.13.1 |
| Docker image | `titikrintis-spark:4.3.0-h3` |
| H3 | 4.5.1 |
| Shapely | 2.1.2 |

### 2.2 Arsitektur Spark Cluster

Cluster dijalankan menggunakan Docker Compose dengan konfigurasi:

| Komponen | Jumlah | Konfigurasi |
|---|---:|---|
| Spark Master | 1 | 768 MiB |
| Spark Worker | 2 | Masing-masing 1536 MiB |
| Core Worker | 2 | 1 core per Worker |

Master URL:

`spark://spark-master:7077`

Hasil verifikasi cluster:
- Status Master: `ALIVE`.
- Worker aktif: 2.
- Total core Worker: 2.
- H3 4.5.1 tersedia pada Master dan kedua Worker.
- Shapely 2.1.2 tersedia pada Master dan kedua Worker.

Dengan demikian, lingkungan Spark Standalone berhasil disiapkan dan dapat menerima pekerjaan dari Spark Submit.

## 3. Data OSM Full

### 3.1 Cakupan Wilayah

Profil Full menggunakan data dari tiga provinsi:
1. Jawa Barat.
2. Jawa Tengah.
3. DKI Jakarta.

### 3.2 Data Landing

Hasil ekstraksi OSM Full menghasilkan data berikut:

| Dataset | Jumlah fitur |
|---|---:|
| Bangunan | 31.762.855 |
| Batas | 49.282 |
| Jalan | 1.999.335 |
| Usaha | 190.084 |
| **Total** | **34.001.556** |

Perkiraan ukuran file:
- Bangunan: 7,6 GB.
- Batas: 56 MB.
- Jalan: 710 MB.
- Usaha: 74 MB.

Seluruh fitur pada file GeoJSONSeq yang diperiksa memiliki format JSON valid.

### 3.3 Hasil Bronze Full

Hasil pemrosesan Bronze Full menggunakan Docker Spark Standalone Cluster:

| Dataset | Jumlah baris |
|---|---:|
| OSM Usaha | 190.084 |
| OSM Batas | 49.282 |
| OSM Jalan | 1.999.335 |
| OSM Bangunan | 31.762.855 |
| **Total** | **34.001.556** |

Keempat dataset berhasil ditulis ke Parquet dan divalidasi melalui pembacaan ulang. Pada dataset bangunan, distribusi geometri terdiri dari 15.875.821 LineString, 15.878.717 MultiPolygon, dan 8.317 Point. Pemeriksaan NULL pada seluruh kolom wajib menghasilkan nilai 0.

## 4. Benchmark Baseline

### 4.1 Konfigurasi Baseline

Benchmark menggunakan dataset:

`data/landing/full/usaha.geojsonseq`

Jumlah fitur input: 190.084.

Konfigurasi Spark:
- `spark.sql.shuffle.partitions = 8`
- `spark.sql.files.maxPartitionBytes = 16 MiB`

Dua mode pengujian:
- Lokal: `local[2]`.
- Cluster: `spark://spark-master:7077`.

### 4.2 Hasil Benchmark Baseline

| Mode | Master | Waktu |
|---|---|---:|
| Lokal | `local[2]` | 33,76 detik |
| Cluster | Spark Standalone | 108,10 detik |

Kedua pengujian menghasilkan 190.084 baris.

Hasil tersebut menunjukkan bahwa pada workload dataset usaha, eksekusi lokal lebih cepat daripada eksekusi cluster.

### 4.3 Benchmark Tambahan – local[*] vs Docker Cluster

Pengujian tambahan dilakukan menggunakan konfigurasi partisi input 64 MiB dan dataset OSM usaha yang sama. Waktu diukur menggunakan `/usr/bin/time -p` sehingga kedua mode menggunakan metode pengukuran yang sama.

| Mode | Konfigurasi Master | Waktu real |
|---|---|---:|
| Lokal | `local[*]` | 31,74 detik |
| Docker Cluster | `spark://spark-master:7077` | 94,77 detik |

Kedua pengujian menghasilkan 190.084 baris dengan distribusi geometri yang sama: 53.955 Point, 67.878 LineString, dan 68.251 MultiPolygon. Pemeriksaan NULL pada kolom wajib menghasilkan 0.

Pada pengujian ini, `local[*]` menyelesaikan workload sekitar 66,5% lebih cepat daripada Docker Cluster. Durasi cluster sekitar 2,99 kali durasi lokal. Hasil ini merupakan pengukuran satu kali pada masing-masing mode, sehingga belum menggambarkan kestabilan performa jangka panjang.

Catatan: waktu real mencakup overhead startup Spark dan, untuk mode cluster, overhead eksekusi melalui Docker.

Hal ini dapat dipengaruhi oleh overhead komunikasi antar-container, registrasi executor, penjadwalan task, dan distribusi pekerjaan pada cluster.

## 5. Eksperimen Optimasi 1 – Ukuran Partisi Input

### 5.1 Perubahan Konfigurasi

Konfigurasi ukuran maksimum partisi pembacaan file diubah dari 16 MiB menjadi 64 MiB.

Konfigurasi yang digunakan:

```python
.config(
    "spark.sql.files.maxPartitionBytes",
    str(64 * 1024 * 1024)
)
````

Pengujian dilakukan pada mode lokal dan cluster.

### **5.2 Hasil Pengukuran**

| Mode    | 16 MiB       | 64 MiB      | Perubahan         |
| ------- | ------------ | ----------- | ----------------- |
| Lokal   | 33,76 detik  | 24,25 detik | 28,2% lebih cepat |
| Cluster | 108,10 detik | 96,25 detik | 11,0% lebih cepat |

Perubahan persentase dihitung menggunakan rumus:

\\[ \text{Peningkatan} = \frac{T\_{\text{baseline}}-T\_{\text{optimasi}}} {T\_{\text{baseline}}}\times 100\\% \\]

### **5.3 Validasi Hasil**

Seluruh pengujian menghasilkan jumlah baris yang sama:

190.084 baris.

Distribusi geometri:

| Tipe Geometri | Jumlah      |
| ------------- | ----------- |
| Point         | 53.955      |
| LineString    | 67.878      |
| MultiPolygon  | 68.251      |
| **Total**     | **190.084** |

Pemeriksaan NULL pada kolom wajib:

| Kolom         | Jumlah NULL |
| ------------- | ----------- |
| osm_id        | 0           |
| tag           | 0           |
| geometry_type | 0           |
| lat           | 0           |
| lon           | 0           |
| geometry_wkt  | 0           |

Hasil menunjukkan bahwa perubahan konfigurasi partisi tidak mengubah jumlah maupun distribusi data.

### **5.4 Analisis**

Konfigurasi 64 MiB menghasilkan waktu eksekusi lebih rendah daripada konfigurasi 16 MiB pada kedua mode pengujian.

Penurunan waktu:

- Lokal: 9,51 detik.
- Cluster: 11,85 detik.

Hasil ini menunjukkan bahwa pengaturan ukuran partisi input berpengaruh terhadap performa pembacaan dan pemrosesan data pada workload yang diuji.

Namun, pengujian baru dilakukan satu kali untuk setiap konfigurasi sehingga hasilnya masih merupakan pengukuran awal.

## **6. Eksperimen Cache**

### **6.1 Perubahan**

Cache diuji pada DataFrame hasil pembacaan Parquet.

Kode pengujian:

```python
tersimpan = spark.read.parquet(str(output_path)).cache()
```

### **6.2 Hasil Pengukuran**

| Konfigurasi    | Waktu       |
| -------------- | ----------- |
| Baseline lokal | 33,76 detik |
| Dengan cache   | 38,26 detik |

Penggunaan cache meningkatkan waktu eksekusi sekitar 13,3% dibanding baseline.

### **6.3 Analisis**

Pada workload ini, penggunaan cache belum memberikan keuntungan.

Kemungkinan penyebabnya adalah biaya pengelolaan cache lebih besar daripada manfaat penggunaan ulang data pada rangkaian validasi yang dijalankan.

Oleh karena itu, cache tidak dipertahankan pada konfigurasi akhir pipeline benchmark.

## **7. Ringkasan Hasil Eksperimen**

### 7.1 Hasil Pengukuran Awal

| Pengujian       | Mode    | Waktu        |
| --------------- | ------- | ------------ |
| Baseline 16 MiB | Lokal   | 33,76 detik  |
| Baseline 16 MiB | Cluster | 108,10 detik |
| Dengan cache    | Lokal   | 38,26 detik  |
| Partisi 64 MiB  | Lokal   | 24,25 detik  |
| Partisi 64 MiB  | Cluster | 96,25 detik  |

### 7.2 Hasil Pengukuran Ulang

Pengukuran ulang dilakukan pada dataset yang sama, yaitu 190.084 fitur OSM usaha, menggunakan konfigurasi partisi input 64 MiB.

| Pengujian | Mode | Waktu |
|---|---|---:|
| Pengulangan 1 | Lokal 64 MiB | 23,02 detik |
| Pengulangan 1 | Cluster 64 MiB | 72,78 detik |

Hasil pengukuran ulang menunjukkan bahwa konfigurasi lokal masih lebih cepat dibandingkan cluster pada workload ini. Pengukuran ini belum cukup untuk menyimpulkan kestabilan performa karena jumlah pengulangan masih terbatas.

### 7.3 Benchmark local[*] vs Docker Cluster

Pengukuran tambahan menggunakan konfigurasi partisi input 64 MiB menghasilkan:

| Mode | Waktu real |
|---|---:|
| `local[*]` | 31,74 detik |
| Docker Cluster | 94,77 detik |

Spark lokal menyelesaikan workload sekitar 66,5% lebih cepat. Docker Cluster membutuhkan waktu sekitar 2,99 kali durasi lokal. Kedua pengujian menghasilkan 190.084 baris dengan distribusi geometri identik dan tanpa NULL pada kolom wajib.

Hasil ini menunjukkan bahwa untuk workload OSM usaha yang diuji, overhead eksekusi terdistribusi lebih besar daripada keuntungan paralelisme cluster. Hasil masih bersifat pengukuran satu kali per mode.

### 7.4 Analisis

1. Konfigurasi partisi 64 MiB menghasilkan waktu lebih rendah dibandingkan baseline 16 MiB pada pengukuran awal.
2. Penggunaan cache tidak meningkatkan performa pada workload ini.
3. Spark lokal masih lebih cepat daripada Spark Cluster pada dataset usaha yang diuji.
4. Pengukuran ulang menghasilkan waktu yang berbeda dari pengukuran awal, sehingga diperlukan pengujian tambahan untuk menilai konsistensi.
5. Seluruh pengujian menghasilkan 190.084 baris dengan distribusi geometri yang konsisten dan tanpa NULL pada kolom wajib.

## **8. File Bukti**

### **8.1 Log Benchmark**

| Pengujian | File |
|---|---|
| Lokal 16 MiB | `data/logs/benchmark_usaha_local.log` |
| Cluster 16 MiB | `data/logs/benchmark_usaha_cluster_v2.log` |
| Lokal dengan cache | `data/logs/benchmark_usaha_optimized_cache.log` |
| Lokal 64 MiB (awal) | `data/logs/benchmark_usaha_partition64_valid.log` |
| Cluster 64 MiB (awal) | `data/logs/benchmark_usaha_cluster_partition64.log` |
| Lokal 64 MiB (pengulangan) | `data/logs/benchmark_usaha_repeat2_local64.log` |
| Cluster 64 MiB (pengulangan) | `data/logs/benchmark_usaha_repeat_cluster64.log` |
| Lokal `local[*]` 64 MiB (pengukuran waktu) | `data/logs/bronze_usaha_local_star_timed_w4.log` |
| Docker Cluster 64 MiB (pengukuran waktu) | `data/logs/bronze_usaha_cluster_timed_w4.log` |

Catatan: Pengujian `benchmark_usaha_repeat_local64.log` juga tersedia sebagai pengujian tambahan, tetapi belum mencatat waktu dengan `/usr/bin/time`.

### **8.2 Output Parquet**

| Pengujian | Direktori |
|---|---|
| Lokal baseline | `data/bronze/full/osm_usaha_benchmark_local` |
| Cluster baseline | `data/bronze/full/osm_usaha_benchmark_cluster_v2` |
| Lokal dengan cache | `data/bronze/full/osm_usaha_optimized_cache` |
| Lokal 64 MiB (awal) | `data/bronze/full/osm_usaha_partition64_valid` |
| Cluster 64 MiB (awal) | `data/bronze/full/osm_usaha_cluster_partition64` |
| Lokal 64 MiB (pengulangan pertama) | `data/bronze/full/osm_usaha_repeat_local64` |
| Lokal 64 MiB (pengulangan kedua) | `data/bronze/full/osm_usaha_repeat2_local64` |
| Cluster 64 MiB (pengulangan) | `data/bronze/full/osm_usaha_repeat_cluster64` |
| Lokal `local[*]` 64 MiB | `data/bronze/full/osm_usaha_local_star_w4` |
| Lokal `local[*]` 64 MiB (pengukuran waktu) | `data/bronze/full/osm_usaha_local_star_timed_w4` |
| Docker Cluster 64 MiB (pengukuran waktu) | `data/bronze/full/osm_usaha_cluster_timed_w4` |
| Full OSM usaha (cluster) | `data/bronze/full/osm_usaha_cluster_w4` |
| Full OSM batas (cluster) | `data/bronze/full/osm_batas_cluster_w4` |
| Full OSM jalan (cluster) | `data/bronze/full/osm_jalan_cluster_w4` |
| Full OSM bangunan (cluster) | `data/bronze/full/osm_bangunan_cluster_w4` |

## **9. Kesimpulan Week 4**

Implementasi Spark Standalone Cluster menggunakan Docker berhasil dijalankan dengan satu Master dan dua Worker. Dependensi H3 dan Shapely berhasil diverifikasi pada seluruh container.

Pemrosesan data OSM Full kategori usaha berhasil dilakukan menggunakan Spark lokal dan Spark Cluster, dengan hasil 190.084 baris. Distribusi geometri terdiri dari 53.955 Point, 67.878 LineString, dan 68.251 MultiPolygon. Pemeriksaan menunjukkan tidak terdapat NULL pada kolom wajib.

Eksperimen optimasi pertama dilakukan dengan mengubah konfigurasi `spark.sql.files.maxPartitionBytes` dari 16 MiB menjadi 64 MiB. Pada pengukuran awal, waktu pemrosesan lokal berubah dari 33,76 detik menjadi 24,25 detik, sedangkan cluster berubah dari 108,10 detik menjadi 96,25 detik.

Pengukuran ulang konfigurasi 64 MiB menghasilkan 23,02 detik untuk Spark lokal dan 72,78 detik untuk Spark Cluster. Hasil ini memperlihatkan bahwa Spark lokal masih lebih cepat untuk workload yang diuji. Namun, jumlah pengukuran ulang masih terbatas sehingga hasil belum dapat dianggap sebagai estimasi performa yang stabil.

Pemrosesan OSM Full menggunakan Docker Spark Standalone Cluster juga berhasil dilakukan pada empat dataset, yaitu usaha sebanyak 190.084 baris, batas sebanyak 49.282 baris, jalan sebanyak 1.999.335 baris, dan bangunan sebanyak 31.762.855 baris. Total data yang berhasil diproses mencapai 34.001.556 baris. Seluruh output ditulis ke format Parquet dan diperiksa kembali.

Benchmark tambahan dengan konfigurasi partisi input 64 MiB membandingkan `local[*]` dan Docker Cluster pada dataset usaha yang sama. Waktu real yang tercatat masing-masing 31,74 detik dan 94,77 detik. Pengukuran ini menunjukkan bahwa Spark lokal lebih cepat pada workload tersebut, dengan catatan bahwa waktu mencakup startup Spark dan overhead Docker pada pengujian cluster.

Dengan demikian, Week 4 telah mencakup implementasi Spark Standalone Cluster, verifikasi dependensi H3 dan Shapely pada container, pemrosesan profil OSM Full tiga provinsi, perbandingan `local[*]` dengan cluster, serta pengukuran optimasi tahap pertama melalui perubahan ukuran partisi input dari 16 MiB menjadi 64 MiB. Hasil benchmark tetap perlu dipahami sebagai pengukuran terbatas, bukan klaim performa yang berlaku untuk seluruh jenis workload.

Eksperimen cache menghasilkan waktu 38,26 detik, lebih lambat dibandingkan baseline lokal 33,76 detik. Oleh karena itu, cache tidak dipertahankan dalam konfigurasi benchmark.

Secara keseluruhan, Week 4 telah menghasilkan infrastruktur Spark Cluster, validasi dependensi, pemrosesan Bronze OSM Full kategori usaha, serta pengukuran awal optimasi ukuran partisi input. Pengujian dataset bangunan berskala besar, optimasi lanjutan, dan analisis Spark UI masih menjadi pekerjaan berikutnya.
