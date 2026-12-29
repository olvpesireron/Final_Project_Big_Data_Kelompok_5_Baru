# Aturan produk (FP-Growth), Issue #47

## Data
- Data **sintetis** dari Dev 1, versi 25 Desember 2026 (`item_transaksi`, `transaksi_pos`), lapisan **Bronze**.
- Data Silver transaksi belum dipakai.

## Langkah pengolahan
1. Buang transaksi bertotal negatif, bertanggal di masa depan, `id_trx` ganda, dan produk kosong.
2. Susun satu keranjang per struk.
3. Jalankan FP-Growth (Spark MLlib) per jenis usaha.
4. Simpan hanya aturan dengan lift > 1.

Parameter: `minSupport = 0.01`, `minConfidence = 0.2`.

## Arti kolom `gold_aturan_produk`
- `jenis_usaha`: jenis usaha.
- `antecedent`, `consequent`: jika membeli ini, juga membeli itu.
- `support`: bagian struk yang memuat semua produk dalam aturan.
- `confidence`: dari struk yang memuat antecedent, bagian yang juga memuat consequent.
- `lift`: confidence dibanding peluang umum consequent. Di atas 1 berarti berkaitan positif.
- `n_keranjang`: jumlah struk jenis usaha itu.

## Hasil (dijalankan 30 Desember 2026, Google Colab)
Total 108 aturan.

| Jenis usaha | Keranjang | Aturan | Lift tertinggi |
|---|---|---|---|
| Warung makan | 771 | 7 | 1,041 |
| Kedai kopi | 889 | 12 | 1,093 |
| Toko kelontong | 792 | 15 | 1,188 |
| Laundry | 816 | 4 | 1,018 |
| Bengkel motor | 438 | 9 | 1,040 |
| Konter pulsa dan aksesori HP | 1049 | 15 | 1,152 |
| Fotokopi dan percetakan | 768 | 7 | 1,030 |
| Pangkas rambut | 835 | 7 | 1,037 |
| Toko roti dan kue | 833 | 16 | 1,208 |
| Katering | 892 | 4 | 1,028 |
| Toko bangunan | 812 | 7 | 1,029 |
| Toko pakaian | 1012 | 5 | 1,031 |

Contoh (Toko kelontong): Minuman + Air mineral -> Makanan ringan, support 0,18, confidence 0,55, lift 1,17.

## Keterbatasan
- Lift rendah (paling tinggi 1,208), jadi kaitan antarproduk **lemah**.
- Belum ada uji signifikansi; aturan dengan lift sangat dekat 1 bisa jadi hanya kebetulan.
- Data sintetis, sehingga pola tidak mewakili perilaku pembeli nyata.
- Belum diuji di klaster Docker.
