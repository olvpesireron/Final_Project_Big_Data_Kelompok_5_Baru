"""Titik masuk aplikasi rekomendasi UMKM.

Kerangka Progres 1: halaman dan navigasi sudah tersedia, sedangkan data
rekomendasi akan dihubungkan ke Gold pada progres berikutnya.
"""

import streamlit as st

from auth import is_logged_in, render_login_page, render_login_status, require_admin
from data import get_application_status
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

PAGES = {
    "Beranda": "Mulai dari sini untuk memahami aplikasi.",
    "Wizard Rekomendasi": "Masukkan modal, minat, wilayah, dan toleransi risiko.",
    "Peta Peluang": "Peta akan menampilkan sel peluang, pesaing, dan batas wilayah.",
    "Produk dan Harga": "Produk awal dan harga rekomendasi akan tampil di halaman ini.",
    "Kalkulator Modal dan BEP": "Hitung modal, laba, BEP, dan lama balik modal.",
    "Rencana Usaha Saya": "Simpan, bagikan, dan unduh rencana usaha dalam PDF.",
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
st.sidebar.divider()
selected_page = st.sidebar.radio(
    "Navigasi",
    list(PAGES),
    format_func=lambda page: f"{NAV_ICONS[page]}  {page}",
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.caption("Progres 1 • Kerangka aplikasi")

render_login_status()

if selected_page == "Beranda":
    st.markdown(
        """
        <section class="hero-panel">
          <div class="brand-kicker">TitikRintis • Data simulasi</div>
          <h1 class="brand-title">Cari usaha yang <span>cocok.</span></h1>
          <p class="brand-subtitle">Temukan titik awal usaha yang lebih terarah - dari modal, lokasi, produk, sampai perkiraan balik modal.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    filter_1, filter_2, filter_3, filter_4 = st.columns([1.2, 1.2, 1.2, 1])
    with filter_1:
        st.selectbox("Modal tersedia", ["Rp10.000.000", "Rp20.000.000", "Rp30.000.000", "Rp50.000.000"])
    with filter_2:
        st.selectbox("Minat usaha", ["Makanan & minuman", "Jasa", "Ritel"])
    with filter_3:
        st.selectbox("Wilayah", ["Akan diisi dari data Gold"])
    with filter_4:
        st.write("")
        st.button("Cari Rekomendasi", disabled=True, use_container_width=True, help="Data Gold akan dihubungkan pada Progres 2.")

    recommendation_col, map_col, detail_col = st.columns([1, 2.15, 1.6], gap="small")
    with recommendation_col:
        st.markdown("<div class='dashboard-panel'><h2>5 Rekomendasi</h2><div class='recommendation active'><span class='rank'>1</span> Toko roti dan kue</div><div class='recommendation'><span class='rank'>2</span> Warung makan</div><div class='recommendation'><span class='rank'>3</span> Kedai minuman</div><div class='recommendation'><span class='rank'>4</span> Sarapan rumahan</div><div class='recommendation'><span class='rank'>5</span> Jajanan pasar</div></div>", unsafe_allow_html=True)
    with map_col:
        st.markdown("<div class='dashboard-panel'><h2>Peta Peluang Usaha</h2><div class='map-canvas'><div class='hex mid' style='top:40px;left:180px'>Area B</div><div class='hex low' style='top:135px;left:55px'>Area E</div><div class='hex low' style='top:138px;right:40px'>Area C</div><div class='hex focus' style='top:180px;left:185px'>Area A</div><div class='hex mid' style='bottom:35px;left:75px'>Area D</div><div class='hex mid' style='bottom:38px;right:58px'>Area F</div><span class='map-pin' style='top:105px;left:88px'>●</span><span class='map-pin' style='top:115px;right:90px'>●</span><span class='map-pin' style='bottom:48px;left:48%'>●</span></div><div class='legend'>■ Tinggi &nbsp; ■ Sedang &nbsp; ■ Rendah &nbsp; ● Pesaing &nbsp; • Data simulasi</div></div>", unsafe_allow_html=True)
    with detail_col:
        st.markdown("<div class='dashboard-panel'><div class='detail-header'><div class='section-label' style='color:#E7F5ED'>Rekomendasi utama</div><h2>Toko roti dan kue</h2><div>Area A • Wilayah simulasi</div></div><div class='detail-line'><span>Modal awal</span><strong>Rp25.000.000</strong></div><div class='detail-line'><span>Biaya bulanan</span><strong>Rp5.000.000</strong></div><h3>Produk utama</h3><p>• Brownies - Rp15.000<br>• Roti manis - Rp8.000</p><div class='detail-line'><span><strong>BEP</strong></span><strong>500 unit/bulan</strong></div><p><strong>Perkiraan balik modal</strong></p><div style='display:flex;gap:6px'><div class='scenario optimis'>Optimis<strong>9 bln</strong></div><div class='scenario realistis'>Realistis<strong>13 bln</strong></div><div class='scenario pesimis'>Pesimis<strong>20 bln</strong></div></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='notice'>Ini adalah tampilan simulasi untuk Progres 1. Nilai rekomendasi, peta, modal, dan BEP akan berasal dari data Gold pada progres berikutnya.</div>", unsafe_allow_html=True)
else:
    st.markdown("<div class='section-label'>TitikRintis • Progres 1</div>", unsafe_allow_html=True)
    st.header(selected_page)
    st.write(PAGES[selected_page])

if selected_page == "Wizard Rekomendasi":
    first, second = st.columns(2)
    with first:
        st.number_input("Modal maksimal (Rp)", min_value=0, step=1_000_000, format="%d")
        st.selectbox("Minat usaha", ["Kuliner", "Jasa", "Ritel"])
    with second:
        st.selectbox("Wilayah", ["Akan diisi dari data Gold"])
        st.select_slider("Toleransi risiko", options=["Rendah", "Sedang", "Tinggi"], value="Sedang")
    st.button("Cari Rekomendasi", disabled=True, help="Data Gold akan dihubungkan pada Progres 2.")

if selected_page == "Peta Peluang":
    render_map_notice()

if selected_page == "Pipeline dan Kualitas Data":
    if require_admin():
        metric_1, metric_2, metric_3 = st.columns(3)
        metric_1.metric("Sumber data", "Gold", "Target P2")
        metric_2.metric("Status pipeline", "Belum terhubung", "Progres 1")
        metric_3.metric("Peta offline", "Direncanakan", "Progres 3")
        st.info(get_application_status())

st.divider()
st.caption("© OpenStreetMap contributors • TitikRintis")
