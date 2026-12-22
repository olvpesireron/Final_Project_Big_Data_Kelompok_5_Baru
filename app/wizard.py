"""Wizard awal rekomendasi berdasarkan kandidat dari Gold DuckDB."""

import streamlit as st

from data import get_data_version, get_wizard_options, rekomendasi
from finance_ui import UNITS, decimal, payback, rupiah


def render_wizard():
    st.info("Skor prototipe berbasis OSM. Biaya berdasarkan acuan dan estimasi; penjualan dan laba merupakan simulasi. Perkiraan berbasis data, bukan jaminan keuntungan.")
    st.caption("Filter toleransi risiko belum tersedia karena Gold belum memiliki kolom risiko.")

    try:
        options = get_wizard_options()
        version = get_data_version()
    except FileNotFoundError:
        st.warning("Database Gold belum tersedia. Letakkan gold_silver.duckdb di folder dist proyek.")
        return
    except Exception as exc:
        st.error(f"Data Gold tidak dapat dibaca. {exc}")
        return

    if options.empty:
        st.warning("Belum ada pilihan wilayah dan minat dari rekomendasi Gold.")
        return

    wilayah = st.selectbox("Wilayah", options["kabupaten"].unique().tolist())
    categories = options.loc[options["kabupaten"] == wilayah, "kategori_minat"].tolist()
    with st.form(f"wizard_gold_{wilayah}"):
        minat = st.selectbox("Minat usaha", categories, format_func=str.title)
        modal = st.number_input("Modal maksimal (Rp)", min_value=0, value=30_000_000, step=1_000_000, format="%d")
        submitted = st.form_submit_button("Cari Rekomendasi", type="primary")

    search_key = (version, wilayah, minat, modal)
    if submitted:
        try:
            st.session_state["gold_search"] = (search_key, rekomendasi(modal, minat, wilayah))
        except Exception as exc:
            st.error(f"Rekomendasi tidak dapat dimuat. {exc}")
            return wilayah
    saved = st.session_state.get("gold_search")
    if saved is None or saved[0] != search_key:
        return wilayah
    results = saved[1]

    if results.empty:
        st.warning("Belum ada rekomendasi yang cocok. Coba naikkan batas modal atau pilih minat atau wilayah lain.")
        return wilayah

    st.subheader(f"{len(results)} rekomendasi")
    if results["skor"].isna().all():
        st.caption("Skor peluang belum tersedia. Hasil diurutkan dari modal awal terendah.")
    for rank, (_, row) in enumerate(results.iterrows(), 1):
        unit = UNITS.get(row["jenis_usaha"], "unit")
        with st.container(border=True):
            st.subheader(f"{rank}. {row['jenis_usaha']}")
            st.caption(f"{row['kecamatan']} · {row['kabupaten']} · H3 {row['h3_8']}")
            a, b, c = st.columns(3)
            a.metric("Skor peluang", decimal(row["skor"]))
            b.metric("Modal awal (estimasi)", rupiah(row["modal_awal"]))
            c.metric("BEP per bulan", f"{decimal(row['bep_unit'])} {unit}")
            st.write(f"Penjualan realistis (simulasi): {decimal(row['q_realistis'])} {unit}/bulan")
            for col, scenario in zip(st.columns(3), ("pesimis", "realistis", "optimis")):
                with col:
                    st.markdown(f"**{scenario.title()}**")
                    st.write(f"Laba: {rupiah(row[f'laba_{scenario}'])}")
                    st.caption(payback(row[f"balik_modal_{scenario}"], row[f"laba_{scenario}"]))
            if st.button("Gunakan di Kalkulator BEP", key=f"calc_{rank}_{row['h3_8']}_{row['jenis_usaha']}"):
                st.session_state["finance_candidate"] = (row["jenis_usaha"], row["h3_8"])
                st.success("Kandidat dipilih. Buka menu Kalkulator Modal dan BEP.")
    return wilayah
