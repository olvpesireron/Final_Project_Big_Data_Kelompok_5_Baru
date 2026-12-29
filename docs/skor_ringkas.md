# Skor peluang multi-resolusi, Issue #48

Melanjutkan skor res 8 (`prototipe_skor_p2.md`) ke H3 res 6 dan kabupaten.

## Rumus
- A = total usaha di wilayah / banyak sel res 8 di wilayah itu
- C = usaha sejenis di wilayah / banyak sel res 8
- Skor = 100 x ln(1+A) / maks ln(1+A) pada level itu / (1+C)

A menggambarkan keramaian, C persaingan. Skor dihitung dari jumlah usaha (aditif), bukan dari rata-rata skor res 8. Angka cincin tetangga tidak dijumlahkan karena usaha yang sama akan terhitung berulang.

## Keluaran
Tabel `gold_skor_peluang_ringkas`: `level`, `wilayah`, `jenis_usaha`, `n_sel`, `n_usaha_total`, `n_pesaing`, `skor`.

## Hasil (30 Desember 2026, Silver OSM Kota Bandung)
| Level | Baris | Total usaha 12 jenis | Skor terendah - tertinggi |
|---|---|---|---|
| res6 | 120 | 3127 | 6,37 - 96,99 |
| kabupaten | 12 | 3127 | 12,24 - 99,46 |

## Contoh hitungan (kabupaten)
Laundry: 42 usaha di 184 sel, C = 42/184 = 0,228. Karena hanya satu wilayah, bagian keramaian bernilai 1, sehingga skor = 100 / 1,228 = 81,42.

## Pengujian
`tests/test_skor_ringkas.py`: 5 uji lulus.

## Keterbatasan
- Hanya satu kabupaten, jadi di level itu urutan skor hanya ditentukan jumlah pesaing.
- Katering mendapat skor 99,46 karena hanya tercatat 1 usaha di OSM. Ini bisa berarti data OSM belum lengkap, bukan peluang besar.
- Keramaian diperkirakan dari jumlah usaha OSM; data bangunan, jalan, dan POS belum dipakai.
- Belum dibandingkan dengan baseline.
