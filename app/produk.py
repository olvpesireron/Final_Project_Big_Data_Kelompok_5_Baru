"""Tampilkan harga acuan dan aturan belanja berdasarkan jenis usaha."""

import streamlit as st

from data import get_business_types, get_products
from finance_ui import decimal, rupiah


def render_products():
    try:
        kinds = get_business_types()
        if not kinds:
            st.info("Belum ada jenis usaha di Gold.")
            return
        selected = st.session_state.get("produk_pilihan")
        kind = st.selectbox("Jenis usaha", kinds, index=kinds.index(selected) if selected in kinds else 0)
        products, rules = get_products(kind)
    except Exception as exc:
        st.warning(f"Data produk belum dapat dibaca. {exc}")
        return
    st.subheader("Daftar produk dan harga")
    if products is None or products.empty:
        st.info("Daftar harga belum tersedia untuk usaha ini.")
    else:
        if "frekuensi" not in products:
            st.caption("Harga simulasi dari katalog transaksi sintetis Isna. Urutan alfabetis, bukan peringkat penjualan.")
        else:
            st.caption("Harga rata-rata dari transaksi sintetis, bukan harga pasar. Frekuensi menunjukkan jumlah struk yang memuat produk.")
        display = products.copy()
        display["harga"] = display["harga"].map(rupiah)
        st.dataframe(display.rename(columns={"produk": "Produk", "harga": "Harga acuan", "frekuensi": "Jumlah struk"}), hide_index=True)
    st.subheader("Sering dibeli bersama")
    if rules is None:
        st.info("Pola pembelian belum tersedia. Gunakan file Gold dari PR #81 yang berisi gold_aturan_produk dan gold_produk_awal.")
    elif rules.empty:
        st.info("Belum ada pasangan produk yang memenuhi syarat untuk jenis usaha ini.")
    else:
        st.caption("Simulasi transaksi sintetis. Lift di atas 1 menunjukkan keterkaitan positif, bukan jaminan penjualan.")
        for _, rule in rules.iterrows():
            with st.container(border=True):
                st.write(" + ".join(rule["antecedent"]) + " → " + " + ".join(rule["consequent"]))
                st.caption(f"Dari struk yang memuat produk di kiri, {decimal(100 * rule['confidence'])}% juga memuat produk di kanan. "
                           f"Support {decimal(100 * rule['support'])}% · Lift {rule['lift']:.3f} · {rule['n_keranjang']} struk dianalisis.")
