"""Peta offline aplikasi TitikRintis."""

import streamlit as st
import pydeck as pdk
import h3


def peta_offline(cells, batas_geojson=None, pesaing=None):
    cells = cells.copy()

    cells = cells[
        cells["h3_8"].apply(
            lambda x: isinstance(x, str) and h3.is_valid_cell(x)
        )
    ].copy()

    cells = cells.dropna(subset=["lat", "lon"])

    if cells.empty:
        st.warning("Data sel H3 belum tersedia.")
        return

    if "warna_hex" in cells:
        cells["warna"] = cells["warna_hex"].map(
            lambda color: [int(color[i:i + 2], 16) for i in (1, 3, 5)] + [180]
        )
    else:
        cells["warna"] = [[50, 154, 181, 150] for _ in range(len(cells))]
        cells["label_skor"] = "Belum tersedia"
        cells["jenis_usaha"] = "Semua usaha"

    layers = [
        pdk.Layer(
            "H3HexagonLayer",
            data=cells,
            get_hexagon="h3_8",
            get_fill_color="warna",
            pickable=True,
            extruded=False,
            stroked=True,
            get_line_color=[120, 230, 255],
            line_width_min_pixels=1
        )
    ]

    if batas_geojson:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                data=batas_geojson,
                stroked=True,
                filled=False,
                get_line_color=[150, 150, 150],
                line_width_min_pixels=2
            )
        )

    if pesaing is not None and not pesaing.empty:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=pesaing,
                get_position="[lon, lat]",
                get_fill_color=[255, 100, 100],
                get_radius=30,
                radius_min_pixels=3,
                pickable=True
            )
        )

    view = pdk.ViewState(
        latitude=float(cells["lat"].mean()),
        longitude=float(cells["lon"].mean()),
        zoom=12,
        pitch=0
    )

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view,
        map_provider=None,
        map_style=None,
        tooltip={
            "text": "{jenis_usaha}\nKecamatan: {kecamatan}\nKabupaten: {kabupaten}\nSkor: {label_skor}"
        }
    )

    st.info("Mode offline: peta tanpa latar")

    st.pydeck_chart(deck, height=550)

    st.caption("© OpenStreetMap contributors")
    st.caption("Klik sel untuk membaca lokasi dan skor peluang usaha.")
