"""Kalkulator BEP interaktif dengan acuan Gold dan fungsi keuangan R2."""

from math import ceil

import pandas as pd
import streamlit as st

from data import get_finance_candidates
from finance_ui import UNITS, decimal, payback, rupiah
from pipeline.gold.keuangan import FAKTOR_SKENARIO, bep, tiga_skenario


def render_kalkulator(read_only=False):
    st.info("Biaya berdasarkan acuan dan estimasi; penjualan dan laba merupakan simulasi. Perkiraan berbasis data, bukan jaminan keuntungan.")
    try:
        options = get_finance_candidates()
    except Exception as exc:
        st.warning(f"Data acuan Gold belum bisa dibaca: {exc}")
        return
    if options.empty:
        st.warning("Gold belum mempunyai kandidat dengan data keuangan lengkap.")
        return

    selected = st.session_state.get("finance_candidate")
    keys = list(zip(options["jenis_usaha"], options["h3_8"]))
    default_index = keys.index(selected) if selected in keys else 0
    index = st.selectbox(
        "Pilih kandidat usaha dari Gold",
        list(range(len(options))),
        index=default_index,
        format_func=lambda i: f"{options.iloc[i]['jenis_usaha']} · {options.iloc[i]['kecamatan']} · {options.iloc[i]['h3_8']}",
        key=f"finance_select_{selected}",
    )
    row = options.iloc[index]
    unit = UNITS.get(row["jenis_usaha"], "unit")
    st.caption(f"{row['kabupaten']} · Skor prototipe: {decimal(row['skor'])} · Satuan: {unit}")
    with st.form(f"bep_form_{row['jenis_usaha']}_{row['h3_8']}"):
        a, b = st.columns(2)
        with a:
            modal = st.number_input("Modal awal (Rp)", min_value=0.0, value=float(row["modal_awal"]), step=100000.0, disabled=read_only)
            tetap = st.number_input("Biaya tetap per bulan (Rp)", min_value=0.0, value=float(row["biaya_tetap"]), step=100000.0, disabled=read_only)
            q = st.number_input(f"Penjualan realistis ({unit}/bulan)", min_value=0.0, value=float(row["q_realistis"]), step=1.0, disabled=read_only)
        with b:
            harga = st.number_input(f"Harga jual per {unit} (Rp)", min_value=0.0, value=float(row["harga"]), step=100.0, disabled=read_only)
            variabel = st.number_input(f"Biaya variabel per {unit} (Rp)", min_value=0.0, value=float(row["biaya_var"]), step=100.0, disabled=read_only)
            st.caption("Akses Analis Dinas: lihat nilai Gold." if read_only else "Ubah nilai acuan untuk mencoba kondisi usaha sendiri.")
        st.form_submit_button("Hitung BEP", type="primary", disabled=read_only)

    if read_only:
        modal, tetap, q, harga, variabel = (float(row[k]) for k in ("modal_awal", "biaya_tetap", "q_realistis", "harga", "biaya_var"))

    inputs = dict(biaya_tetap=tetap, harga=harga, biaya_var=variabel, modal=modal, q=q)
    result = bep(**inputs)
    if result["bep_unit"] is None:
        st.error("Harga jual harus lebih besar dari biaya variabel per unit agar titik impas dapat dihitung.")
        return

    a, b, c = st.columns(3)
    a.metric("BEP penjualan/bulan", f"{ceil(result['bep_unit']):,} {unit}".replace(",", "."))
    b.metric("BEP omzet/bulan", rupiah(result["bep_rp"]))
    c.metric("Laba realistis/bulan", rupiah(result["laba"]))

    st.subheader("Perbandingan tiga skenario")
    scenarios = tiga_skenario(**inputs)
    for col, name in zip(st.columns(3), FAKTOR_SKENARIO):
        with col:
            with st.container(border=True):
                st.markdown(f"**{name.title()}**")
                st.caption(f"Penjualan: {decimal(q * FAKTOR_SKENARIO[name])} {unit}/bulan")
                st.metric("Laba bulanan", rupiah(scenarios[name]["laba"]))
                st.write(payback(scenarios[name]["balik_modal_bulan"], scenarios[name]["laba"]))

    st.subheader("Grafik titik impas")
    boundary = result["bep_unit"]
    end = max(1.0, boundary * 1.25, q * 1.2)
    quantities = sorted({end * i / 60 for i in range(61)} | {boundary, q})
    chart = pd.DataFrame({
        "Penjualan per bulan": quantities,
        "Pendapatan (Rp)": [harga * n for n in quantities],
        "Total biaya (Rp)": [tetap + variabel * n for n in quantities],
    })
    st.line_chart(chart, x="Penjualan per bulan", y=["Pendapatan (Rp)", "Total biaya (Rp)"])
    st.caption(f"Pada {decimal(boundary)} {unit}/bulan, pendapatan sama dengan total biaya. Di atas titik ini, laba operasional mulai positif.")
