"""Peta peluang usaha TitikRintis."""

from html import escape

import streamlit as st
import socket
from peta_offline import peta_offline

try:
    import folium
    import h3
    from streamlit_folium import st_folium
except ModuleNotFoundError:
    folium = None
    h3 = None
    st_folium = None

from data import get_h3_cells, get_wilayah
from auth import ANALYSIS_ROLES, require_role, is_logged_in


def is_online():
    try:
        with socket.create_connection(
            ("tile.openstreetmap.org", 443),
            timeout=2
        ):
            return True
    except OSError:
        return False


@st.fragment
def render_map_notice(wilayah=None):
    if not require_role(*ANALYSIS_ROLES):
        return
    is_logged_in()
    st.subheader("Peta Peluang Usaha")

    try:
        if wilayah is None:
            wilayah_list = get_wilayah()
            if not wilayah_list:
                st.warning("Data wilayah belum tersedia.")
                return
            wilayah = st.selectbox("Pilih wilayah", wilayah_list)

        cells = get_h3_cells(wilayah)

        if cells.empty:
            st.warning("Data sel H3 belum tersedia.")
            return

        mode = st.radio(
            "Mode peta",
            ["Otomatis", "Offline"],
            horizontal=True
        )

        if mode == "Offline" or not is_online():
            peta_offline(cells)
            return

        if folium is None or h3 is None or st_folium is None:
            peta_offline(cells)
            return

        background = st.radio(
            "Latar peta",
            ["Satelit", "Jalan (OSM)"],
            horizontal=True
        )

        peta = folium.Map(tiles=None, control_scale=True)
        if background == "Satelit":
            folium.TileLayer(
                tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                attr="Esri, Maxar, Earthstar Geographics, and the GIS User Community",
                max_native_zoom=19,
            ).add_to(peta)
        else:
            folium.TileLayer("OpenStreetMap").add_to(peta)

        bounds = []
        for _, row in cells.iterrows():
            cell_id = row["h3_8"]

            if not isinstance(cell_id, str):
                continue

            if not h3.is_valid_cell(cell_id):
                continue

            boundary = h3.cell_to_boundary(cell_id)
            bounds.extend(boundary)
            kecamatan = escape(str(row["kecamatan"])) if row["kecamatan"] is not None else "Belum tersedia"
            kabupaten = escape(str(wilayah))

            folium.Polygon(
                locations=boundary,
                color="#78E6FF",
                weight=2,
                fill=True,
                fill_color="#329AB5",
                fill_opacity=0.22,
                tooltip=kecamatan,
                popup=folium.Popup(
                    f"""
                    <b>ID H3:</b> {cell_id}<br>
                    <b>Kecamatan:</b> {kecamatan}<br>
                    <b>Kabupaten:</b> {kabupaten}
                    """,
                    max_width=300
                )
            ).add_to(peta)

        if not bounds:
            st.warning("Wilayah ini belum memiliki geometri H3 yang valid.")
            return
        peta.fit_bounds(bounds)

        st_folium(
            peta,
            width=None,
            height=550,
            returned_objects=[]
        )

        st.caption("Garis biru menandai cakupan sel H3 dari Gold. Klik sel untuk melihat lokasinya. Latar peta memerlukan internet.")

    except Exception as e:
        st.error(f"Gagal menampilkan peta: {e}")