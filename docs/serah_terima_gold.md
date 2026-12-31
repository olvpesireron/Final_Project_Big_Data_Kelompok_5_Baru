# Serah terima Gold ke Dev 3, Issue #68

## Tabel dan kolom
| Tabel | Baris | Kolom |
|---|---|---|
| demo_info | 1 | is_demo, catatan |
| gold_aturan_produk | 108 | jenis_usaha, antecedent, consequent, support, confidence, lift, n_keranjang |
| gold_cube_peluang | 26 | jenis_usaha, kabupaten, bulan, gid, n_pesaing, n_bangunan, luas_bangunan, omzet, n_trx |
| gold_produk_awal | 43 | jenis_usaha, produk, peringkat, frekuensi, harga_rata_rata |
| gold_rekomendasi | 2208 | h3_8, h3_6, kecamatan, kabupaten, jenis_usaha, kategori_minat, skor, n_pesaing_sekitar, n_bangunan_sekitar, modal_awal, biaya_tetap, harga, biaya_var, q_realistis, bep_unit, laba_pesimis, laba_realistis, laba_optimis, balik_modal_pesimis, balik_modal_realistis, balik_modal_optimis |
| gold_rollup_wilayah | 429 | provinsi, kabupaten, kecamatan, jenis_usaha, gid, n_pesaing, n_bangunan, luas_bangunan, omzet, n_trx |
| gold_sel_h3 | 184 | h3_8, h3_6, lat, lon, provinsi, kabupaten, kecamatan, n_bangunan, luas_bangunan, panjang_jalan_m |
| gold_sensitivitas | 96 | jenis_usaha, kabupaten, variabel, perubahan_persen, balik_modal_realistis, laba_realistis, bep_unit, laba_baseline, balik_modal_baseline, delta_laba, delta_balik_modal, q_baseline, q_skenario, n_sel, catatan |
| gold_skor_peluang_ringkas | 132 | level, wilayah, jenis_usaha, n_sel, n_usaha_total, n_pesaing, skor |

## Contoh pencarian
Modal maksimum Rp30,000,000, minat kuliner, wilayah Kota Bandung. Hasil: 5 baris. Urutan sama dengan app/data.py.

| jenis_usaha | kecamatan | h3_8 | skor | modal_awal | laba_realistis | bep_unit | balik_modal_pesimis | balik_modal_realistis | balik_modal_optimis |
|---|---|---|---|---|---|---|---|---|---|
| Katering | Sumur Bandung | 888c1479e1fffff | 100.0 | 19000000 | 2,660,734.0 | 1,328.6 | - | 7.1 | 3.0 |
| Katering | Coblong | 888c16b6d3fffff | 99.9 | 19000000 | 2,649,234.0 | 1,328.6 | - | 7.2 | 3.0 |
| Katering | Sumur Bandung | 888c1479e7fffff | 99.8 | 19000000 | 2,637,734.0 | 1,328.6 | - | 7.2 | 3.1 |
| Katering | Bandung Wetan | 888c1479adfffff | 98.1 | 19000000 | 2,453,734.0 | 1,328.6 | - | 7.7 | 3.2 |
| Katering | Sumur Bandung | 888c1479e3fffff | 97.9 | 19000000 | 2,430,734.0 | 1,328.6 | - | 7.8 | 3.2 |

## Produk awal untuk hasil di atas
- Katering: Lauk, Paket nasi, Minuman

## Masih simulasi atau belum tersedia
- Biaya berasal dari CSV acuan atau asumsi.
- Penjualan (Q), laba, BEP, dan balik modal adalah simulasi.
- Skor adalah prototipe berbasis data usaha OSM.
- Produk dan harga rata-rata berasal dari transaksi sintetis, bukan harga_produk.csv seperti di kontrak.
- Balik modal kosong (-) berarti belum balik modal.
- Data bangunan, jalan, dan omzet POS belum dipakai.
