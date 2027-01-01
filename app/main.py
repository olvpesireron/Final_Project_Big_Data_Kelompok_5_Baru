"""Titik masuk aplikasi rekomendasi UMKM.

Kerangka Progres 1: halaman dan navigasi sudah tersedia, sedangkan data
rekomendasi akan dihubungkan ke Gold pada progres berikutnya.
"""

import streamlit as st

from auth import ANALYSIS_ROLES, PAGE_ROLES, allowed_pages, is_logged_in, monitor_session, render_login_page, render_login_status, require_admin, require_role
from data import get_application_status
from wizard import render_wizard
from produk import render_products
from rencana import render_plans
from auth import read_audit
from kalkulator import render_kalkulator
from peta import render_map_notice


st.set_page_config(page_title="TitikRintis", page_icon="◉", layout="wide")

st.markdown(
    """
    <style>
    :root {
        --ink: #26354A;
        --muted: #68758A;
        --cream: #F7F8FD;
        --paper: #FFFFFF;
        --terracotta: #D9777B;
        --terracotta-dark: #B85A65;
        --sun: #E9C46A;
        --sage: #78BFA5;
    }
    .stApp { background: var(--cream); color: var(--ink); }
    [data-testid="stSidebar"] {
        background: radial-gradient(circle at 8% 8%, #FFE8B5 0 8%, transparent 8.5%), radial-gradient(circle at 88% 13%, #CBE9FF 0 10%, transparent 10.5%), linear-gradient(180deg, #F5F0FF 0%, #EEF7F5 55%, #FFF6EC 100%);
        border-right: 1px solid #E2E4EF;
    }
    [data-testid="stSidebar"] * { color: var(--ink) !important; }
    [data-testid="stSidebar"] .stRadio label {
        background: rgba(255,255,255,.66); border: 1px solid rgba(220,225,235,.9);
        border-radius: 12px; font-weight: 650; padding: .52rem .6rem; margin: .28rem 0;
    }
    [data-testid="stSidebar"] .stRadio label:hover { background: #FFFFFF; box-shadow: 0 5px 14px rgba(93,108,135,.12); transform: translateX(2px); }
    [data-testid="stSidebar"] .stRadio label:has(input:checked) { background: linear-gradient(90deg, #D9CEF0, #DDF2EA); border-color: #AEB7D8; box-shadow: 0 4px 12px rgba(100,110,145,.14); }
    .block-container { max-width: 1180px; padding-top: 2.2rem; padding-bottom: 2rem; }
    .brand-kicker {
        color: var(--terracotta); font-size: 0.82rem; font-weight: 700;
        letter-spacing: 0.14em; text-transform: uppercase; margin-bottom: 0.45rem;
    }
    .brand-title { color: var(--ink); font-size: clamp(2.2rem, 5vw, 4.5rem); line-height: 0.95; margin: 0; }
    .brand-title span { color: var(--terracotta); }
    .brand-subtitle { color: var(--muted); font-size: 1.08rem; max-width: 680px; margin-top: 1rem; }
    .hero-panel {
        background: linear-gradient(120deg, #EEE8FF 0%, #E4F5FA 48%, #FFF0E7 100%);
        border: 1px solid #DEE1ED; border-radius: 22px; padding: 2.2rem;
        margin-bottom: 1.6rem;
    }
    .info-card {
        background: var(--paper); border: 1px solid #E1E5F0; border-radius: 16px;
        padding: 1rem 1.1rem; min-height: 112px;
    }
    .dashboard-panel {
        background: var(--paper); border: 1px solid #E1E5F0; border-radius: 18px;
        padding: 1.15rem; height: 100%;
    }
    .dashboard-panel h2 { font-size: 1.35rem; margin: 0 0 0.9rem; color: var(--ink); }
    .recommendation {
        align-items: center; background: #FAFBFF; border: 1px solid #E1E5F0;
        border-radius: 12px; color: var(--ink); display: flex; font-weight: 700;
        gap: 0.6rem; margin: 0.5rem 0; padding: 0.76rem; width: 100%;
    }
    .recommendation.active { background: linear-gradient(90deg, #8B82BF, #78BFA5); border-color: #7E74B8; color: white; }
    .rank {
        align-items: center; background: #E4F1E9; border-radius: 50%; color: var(--ink);
        display: inline-flex; height: 1.65rem; justify-content: center; min-width: 1.65rem;
    }
    .recommendation.active .rank { background: #FCE2A5; color: var(--ink); }
    .map-canvas {
        background-color: #F4EEE5;
        background-image: linear-gradient(30deg, #E7DDD1 12%, transparent 12.5%, transparent 87%, #E7DDD1 87.5%, #E7DDD1), linear-gradient(150deg, #E7DDD1 12%, transparent 12.5%, transparent 87%, #E7DDD1 87.5%, #E7DDD1), linear-gradient(30deg, #E7DDD1 12%, transparent 12.5%, transparent 87%, #E7DDD1 87.5%, #E7DDD1), linear-gradient(150deg, #E7DDD1 12%, transparent 12.5%, transparent 87%, #E7DDD1 87.5%, #E7DDD1);
        background-position: 0 0, 0 0, 20px 35px, 20px 35px;
        background-size: 40px 70px;
        border-radius: 14px; height: 420px; overflow: hidden; position: relative;
    }
    .hex {
        align-items: center; clip-path: polygon(25% 6%, 75% 6%, 100% 50%, 75% 94%, 25% 94%, 0 50%);
        display: flex; font-weight: 800; justify-content: center; position: absolute;
        text-align: center; width: 150px; height: 135px;
    }
    .hex.high { background: rgba(120, 191, 165, .77); border: 0; color: #164C3E; }
    .hex.mid { background: rgba(169, 215, 245, .86); color: #2F5671; }
    .hex.low { background: rgba(249, 201, 185, .82); color: #6D463C; }
    .hex.focus { background: #A89AD6; box-shadow: 0 0 0 6px #7666AA; color: #2E2851; font-size: 1.15rem; }
    .map-pin { color: #172B3A; font-size: 1.6rem; position: absolute; }
    .legend { color: var(--muted); font-size: .82rem; margin-top: .7rem; }
    .detail-header { background: linear-gradient(120deg, #7D73B5, #78BFA5); border-radius: 13px; color: white; padding: 1rem; }
    .detail-header h2 { color: white; margin: 0; }
    .detail-line { border-bottom: 1px solid #E7DED3; display: flex; justify-content: space-between; padding: .7rem 0; }
    .scenario { border-radius: 11px; padding: .7rem .45rem; text-align: center; }
    .scenario strong { display: block; font-size: 1.15rem; }
    .scenario.optimis { background: #DDEFE6; }
    .scenario.realistis { background: #DCEBFA; }
    .scenario.pesimis { background: #FBE2C9; }
    .info-card h3 { color: var(--ink); font-size: 1rem; margin: 0 0 0.4rem; }
    .info-card p { color: var(--muted); font-size: 0.9rem; margin: 0; }
    .section-label { color: #5C6DB3; font-weight: 700; letter-spacing: 0.08em; font-size: 0.76rem; text-transform: uppercase; }
    .notice {
        background: #E4F3EC; border-left: 5px solid var(--sage); color: #315D50;
        border-radius: 10px; padding: 0.85rem 1rem; margin: 1rem 0;
    }
    .stButton > button {
        background: #7E74B8; color: white; border: 0; border-radius: 9px;
        font-weight: 700; padding: 0.55rem 1.1rem;
    }
    .stButton > button:hover { background: #655A99; color: white; }
    .stSelectbox label, .stNumberInput label, .stSlider label { color: var(--ink) !important; font-weight: 600; }
    [data-testid="stMetric"] { background: var(--paper); border: 1px solid #E1E5F0; border-radius: 14px; padding: 0.75rem; }
    .side-brand { background: rgba(255,255,255,.78); border: 1px solid #E1E5F0; border-radius: 16px; padding: .9rem; }
    .side-brand h2 { font-size: 1.4rem; margin: 0; color: #62589B; }
    .side-brand p { color: var(--muted); font-size: .8rem; margin: .25rem 0 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Pengunjung harus masuk lebih dahulu; navigasi dan data aplikasi baru terlihat
# setelah sesi Administrator berhasil dibuat.
if not is_logged_in():
    render_login_page()
    st.stop()

monitor_session()

PAGES = {
    "Beranda": "Mulai dari sini untuk memahami aplikasi.",
    "Wizard Rekomendasi": "Pilih wilayah, minat usaha, dan batas modal.",
    "Peta Peluang": "Peta akan menampilkan sel peluang, pesaing, dan batas wilayah.",
    "Produk dan Harga": "Lihat harga acuan dan pola belanja untuk jenis usaha pilihanmu.",
    "Kalkulator Modal dan BEP": "Hitung modal, laba, BEP, dan lama balik modal.",
    "Rencana Usaha Saya": "Kelola rencana pribadi dan rencana yang dibagikan kepada Anda.",
    "Pemantauan Wilayah": "Halaman data agregat untuk Analis Dinas.",
    "Pipeline dan Kualitas Data": "Tampilkan status data Gold dan kualitas pipeline.",
}

NAV_ICONS = {
    "Beranda": "⌂",
    "Wizard Rekomendasi": "✦",
    "Peta Peluang": "◈",
    "Produk dan Harga": "◌",
    "Kalkulator Modal dan BEP": "▣",
    "Rencana Usaha Saya": "▤",
    "Pemantauan Wilayah": "◉",
    "Pipeline dan Kualitas Data": "⌁",
}

st.sidebar.markdown(
    "<div class='side-brand'><h2>✦ TitikRintis</h2><p>Mulai usaha dari titik yang tepat.</p></div>",
    unsafe_allow_html=True,
)
role = st.session_state.role
st.sidebar.success(f"Masuk sebagai **{st.session_state.username}** · {role}")
st.sidebar.caption("Progres 4 • Rencana usaha")
st.sidebar.divider()
inbox = role in ("Pendamping UMKM", "Lembaga Pembiayaan")
plan_page = "Rencana Usaha Saya"
def menu_label(page):
    if inbox and page == plan_page:
        return "Rencana yang Dibagikan"
    return page

selected_page = st.sidebar.radio(
    "Navigasi",
    sorted(allowed_pages(role), key=lambda page: page != (plan_page if inbox else "Beranda")),
    format_func=lambda page: f"{NAV_ICONS[page]}  {menu_label(page)}",
    key=f"navigation_{st.session_state.role}",
)
st.sidebar.divider()

render_login_status()

if not require_role(*PAGE_ROLES[selected_page]):
    st.stop()

if selected_page == "Beranda" and inbox:
    st.header("Rencana yang Dibagikan")
    render_plans()
elif selected_page == "Beranda":
    st.markdown(
        """
        <section class="hero-panel">
          <div class="brand-kicker">TitikRintis • Gold DuckDB</div>
          <h1 class="brand-title">Cari usaha yang <span>cocok.</span></h1>
          <p class="brand-subtitle">Cari kandidat usaha berdasarkan wilayah, minat, dan batas modal.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    if st.session_state.role in ANALYSIS_ROLES:
        wilayah = render_wizard()
        if wilayah is not None:
            render_map_notice(wilayah)
    else:
        st.info("Buka Rencana Usaha Saya untuk menilai rencana yang diajukan kepada Anda.")
else:
    st.markdown("<div class='section-label'>TitikRintis • Progres 4</div>", unsafe_allow_html=True)
    st.header(menu_label(selected_page))
    if inbox and selected_page == plan_page:
        st.write("Buka rencana dari pengusaha untuk memberi catatan." if role == "Pendamping UMKM" else "Tinjau rencana yang diajukan untuk pembiayaan.")
    else:
        st.write(PAGES[selected_page])

if selected_page == "Wizard Rekomendasi":
    render_wizard()

if selected_page == "Produk dan Harga":
    render_products()

if selected_page == "Peta Peluang":
    render_map_notice()

if selected_page == "Kalkulator Modal dan BEP":
    render_kalkulator(read_only=st.session_state.role == "Analis Dinas")

if selected_page == "Rencana Usaha Saya":
    render_plans()

if selected_page == "Pipeline dan Kualitas Data":
    if require_admin():
        st.info(get_application_status())
        st.subheader("Log audit")
        st.caption("100 aktivitas terbaru · waktu UTC · tanpa isi rencana atau kata sandi")
        st.dataframe(read_audit(), hide_index=True)

st.divider()
st.caption("© OpenStreetMap contributors • TitikRintis")
