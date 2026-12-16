"""Wizard awal rekomendasi berdasarkan kandidat dari Gold DuckDB."""

import streamlit as st

from data import get_wizard_options, rekomendasi


def render_wizard():
    st.info("Referensi biaya masih demo. Perkiraan berbasis data, bukan jaminan keuntungan.")
    st.caption("Filter toleransi risiko belum tersedia karena Gold belum memiliki kolom risiko.")

    try:
        options = get_wizard_options()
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
        modal = st.number_input("Modal maksimal (Rp)", min_value=0, step=1_000_000, format="%d")
        submitted = st.form_submit_button("Cari Rekomendasi", type="primary")

    if not submitted:
        return wilayah

    try:
        results = rekomendasi(modal, minat, wilayah)
    except Exception as exc:
        st.error(f"Rekomendasi tidak dapat dimuat. {exc}")
        return wilayah

    if results.empty:
        st.warning("Belum ada rekomendasi yang cocok. Coba naikkan batas modal atau pilih minat atau wilayah lain.")
        return wilayah

    st.subheader(f"{len(results)} rekomendasi")
    if results["skor"].isna().all():
        st.caption("Skor peluang belum tersedia. Hasil diurutkan dari modal awal terendah.")
    columns = {
        "jenis_usaha": "Jenis usaha",
        "kecamatan": "Kecamatan",
        "h3_8": "Area H3",
        "modal_awal": "Modal awal demo (Rp)",
        "biaya_tetap": "Biaya tetap demo (Rp/bulan)",
        "bep_unit": "BEP demo (unit/bulan)",
        "balik_modal_realistis": "Balik modal demo (bulan)",
        "skor": "Skor peluang",
    }
    display = results[list(columns)].rename(columns=columns).astype("string")
    st.dataframe(display.fillna("Belum tersedia"), hide_index=True)
    return wilayah
