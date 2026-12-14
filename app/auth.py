"""Kerangka autentikasi lokal.

Implementasi SQLite, argon2id, timeout sesi, lockout, serta RBAC dilakukan
bertahap setelah rancangan Progres 1 disetujui.
"""

import streamlit as st


def render_login_status() -> None:
    """Menampilkan informasi status autentikasi pada Progres 1."""
    st.sidebar.info("Login dan lima role akan diimplementasikan pada progres berikutnya.")
