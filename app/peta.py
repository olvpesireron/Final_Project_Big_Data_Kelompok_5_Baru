"""Kerangka tampilan peta aplikasi."""

import streamlit as st


def render_map_notice() -> None:
    """Menjelaskan rencana peta online dan offline pada Progres 1."""
    st.info("Peta akan memakai data Gold: sel H3, batas wilayah, dan titik pesaing.")
    st.warning("Mode offline: peta tanpa latar akan memakai data vektor lokal.")
