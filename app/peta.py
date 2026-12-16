"""Peta peluang usaha TitikRintis."""

import streamlit as st

try:
    import folium
    import h3
    from streamlit_folium import st_folium
except ModuleNotFoundError:
    folium = None
    h3 = None
    st_folium = None
from data import get_h3_cells, get_wilayah


def render_map_notice():
    st.subheader("Peta Peluang Usaha")

    if folium is None or h3 is None or st_folium is None:
        st.info(
            "Peta interaktif belum tersedia karena dependensi peta belum terpasang. "
            "Login dan fitur lain tetap dapat digunakan."
        )
        return

    try:
        wilayah_list = get_wilayah()

        if not wilayah_list:
            st.warning("Data wilayah belum tersedia.")
            return

        wilayah = st.selectbox(
            "Pilih wilayah",
            wilayah_list
        )

        cells = get_h3_cells(wilayah)

        if cells.empty:
            st.warning("Data sel H3 belum tersedia.")
            return

        peta = folium.Map(
            location=[
                cells["lat"].mean(),
                cells["lon"].mean()
            ],
            zoom_start=12,
            tiles="OpenStreetMap"
        )

        for _, row in cells.iterrows():
            cell_id = row["h3_8"]

            if not isinstance(cell_id, str):
                continue

            if not h3.is_valid_cell(cell_id):
                continue

            boundary = h3.cell_to_boundary(cell_id)

            folium.Polygon(
                locations=boundary,
                color="#64748B",
                weight=1,
                fill=True,
                fill_color="#94A3B8",
                fill_opacity=0.5,
                tooltip=f"{row['kecamatan']}",
                popup=folium.Popup(
                    f"""
                    <b>ID H3:</b> {cell_id}<br>
                    <b>Kecamatan:</b> {row['kecamatan']}<br>
                    <b>Kabupaten:</b> {row['kabupaten']}<br>
                    <b>Skor:</b> Belum ditampilkan
                    """,
                    max_width=300
                )
            ).add_to(peta)

        st.metric("Jumlah data sel H3", len(cells))

        st_folium(
            peta,
            width=None,
            height=550,
            returned_objects=[]
        )

        st.caption("© OpenStreetMap contributors")
        st.caption("Abu-abu: skor peluang belum divisualisasikan.")
        st.info("Data demo Progres 2.")

    except Exception as e:
        st.error(f"Gagal menampilkan peta: {e}")
