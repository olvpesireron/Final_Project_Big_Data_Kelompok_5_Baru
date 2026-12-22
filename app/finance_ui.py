"""Format data keuangan yang sama untuk wizard dan kalkulator."""

import pandas as pd

UNITS = {
    "Warung makan": "porsi", "Kedai kopi": "gelas", "Toko kelontong": "kg beras",
    "Laundry": "kg cucian", "Bengkel motor": "servis + oli",
    "Konter pulsa dan aksesori": "transaksi pulsa",
    "Konter pulsa dan aksesori HP": "transaksi pulsa",
    "Fotokopi dan percetakan": "lembar A4", "Pangkas rambut": "layanan",
    "Toko roti dan kue": "pcs roti", "Katering": "porsi",
    "Toko bangunan": "sak semen", "Toko pakaian": "pcs pakaian",
}


def rupiah(value):
    return "Belum tersedia" if pd.isna(value) else f"Rp{value:,.0f}".replace(",", ".")


def decimal(value):
    return "Belum tersedia" if pd.isna(value) else f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def payback(value, profit):
    if pd.notna(value):
        return f"{decimal(value)} bulan"
    if pd.notna(profit) and profit <= 0:
        return "Belum balik modal"
    return "Belum tersedia"
