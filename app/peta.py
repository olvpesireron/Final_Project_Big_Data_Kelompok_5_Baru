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

import pandas as pd
from data import get_h3_cells, get_wilayah, get_business_types
from finance_ui import decimal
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

        kinds = get_business_types(wilayah)
        if not kinds:
            st.info("Belum ada jenis usaha untuk wilayah ini.")
            return
        jenis = st.selectbox("Skor peluang untuk usaha", kinds)
        cells = get_h3_cells(wilayah, jenis)
        st.caption("Skor prototipe OSM • 0–100, bukan peluang keberhasilan. Abu-abu: belum tersedia. Ungu: < 40 · Biru: 40–< 70 · Hijau: ≥ 70. Batas warna hanya untuk visualisasi.")
        cells["label_skor"] = cells["skor"].map(decimal)
        cells["warna_hex"] = cells["skor"].map(
            lambda s: "#9CA3AF" if pd.isna(s) else "#138665" if s >= 70 else "#347ECB" if s >= 40 else "#9869CB"
        )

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
                fill_color=row["warna_hex"],
                fill_opacity=0.48,
                tooltip=f"{kecamatan} · {escape(jenis)} · Skor {row['label_skor']}",
                popup=folium.Popup(
                    f"""
                    <b>ID H3:</b> {cell_id}<br>
                    <b>Kecamatan:</b> {kecamatan}<br>
                    <b>Kabupaten:</b> {kabupaten}<br>
                    <b>Usaha:</b> {escape(jenis)}<br>
                    <b>Skor:</b> {row['label_skor']}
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

        st.caption("© OpenStreetMap contributors · Klik sel untuk melihat skor dan lokasi. Latar peta memerlukan internet.")

    except Exception as e:
        st.error(f"Gagal menampilkan peta: {e}")
