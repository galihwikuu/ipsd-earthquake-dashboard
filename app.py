import streamlit as st
import pandas as pd
import plotly.express as px
import psycopg2

st.set_page_config(
    page_title="Earthquake Analytics Dashboard (IPSD)",
    page_icon="🌍",
    layout="wide"
)

# 1. Koneksi Database & Caching
@st.cache_data(ttl=300)
def load_data():
    db_url = st.secrets["SUPABASE_DB_URL"]
    conn = psycopg2.connect(db_url)
    try:
        df_events = pd.read_sql("SELECT * FROM earthquake_events ORDER BY event_time_utc DESC", conn)
        df_audit = pd.read_sql("SELECT * FROM pipeline_run_audit ORDER BY executed_at_utc DESC", conn)
        df_quarantine = pd.read_sql(
            "SELECT run_id, raw_event_id, rejection_reason, quarantined_at_utc FROM earthquake_quarantine ORDER BY quarantined_at_utc DESC",
            conn
        )
    finally:
        conn.close()

    if not df_events.empty:
        df_events["event_time_utc"] = pd.to_datetime(df_events["event_time_utc"], utc=True)
        df_events["event_date_utc"] = pd.to_datetime(df_events["event_date_utc"]).dt.date
    return df_events, df_audit, df_quarantine

st.title("🌍 Time-Windowed Earthquake Cloud Analytics Platform")
st.caption("Pipeline: USGS REST API → PySpark (Google Colab) → Supabase PostgreSQL → Streamlit Cloud")

df_events, df_audit, df_quarantine = load_data()

if df_events.empty:
    st.warning("Belum ada data di tabel earthquake_events. Pastikan pipeline ETL sudah dijalankan.")
    st.stop()

# 2. Sidebar Filters (Semua filter wajib)
st.sidebar.header("🔎 Filter Data (UTC)")

# Filter Rentang Tanggal UTC
min_date = df_events["event_date_utc"].min()
max_date = df_events["event_date_utc"].max()
date_range = st.sidebar.date_input(
    "Rentang Tanggal (UTC)",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# Filter Negara / Wilayah
all_regions = sorted(df_events["region_extracted"].dropna().unique().tolist())
selected_regions = st.sidebar.multiselect("Negara / Wilayah", options=all_regions, default=[])

# Filter Magnitudo (Slider + Multi-select Kategori)
mag_min, mag_max = float(df_events["magnitude"].min()), float(df_events["magnitude"].max())
selected_mag_range = st.sidebar.slider("Rentang Magnitudo", mag_min, mag_max, (mag_min, mag_max), step=0.1)
all_mag_cats = sorted(df_events["magnitude_category"].dropna().unique().tolist())
selected_mag_cats = st.sidebar.multiselect("Kategori Magnitudo", options=all_mag_cats, default=all_mag_cats)

# Filter Kedalaman (Slider + Multi-select Kategori)
depth_min, depth_max = float(df_events["depth_km"].min()), float(df_events["depth_km"].max())
selected_depth_range = st.sidebar.slider("Rentang Kedalaman (km)", depth_min, depth_max, (depth_min, depth_max), step=1.0)
all_depth_cats = sorted(df_events["depth_category"].dropna().unique().tolist())
selected_depth_cats = st.sidebar.multiselect("Kategori Kedalaman", options=all_depth_cats, default=all_depth_cats)

# Filter Risiko Domain
tsunami_opt = st.sidebar.selectbox("Flag Tsunami", ["Semua", "Ya (1)", "Tidak (0)"])
all_alerts = sorted(df_events["alert_level"].dropna().unique().tolist())
selected_alerts = st.sidebar.multiselect("Alert Level", options=all_alerts, default=all_alerts)
all_types = sorted(df_events["event_type"].dropna().unique().tolist())
selected_types = st.sidebar.multiselect("Tipe Event", options=all_types, default=all_types)

# 3. Terapkan Filter
df_filtered = df_events.copy()

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_d, end_d = date_range
    df_filtered = df_filtered[(df_filtered["event_date_utc"] >= start_d) & (df_filtered["event_date_utc"] <= end_d)]

if selected_regions:
    df_filtered = df_filtered[df_filtered["region_extracted"].isin(selected_regions)]

df_filtered = df_filtered[
    (df_filtered["magnitude"] >= selected_mag_range[0]) &
    (df_filtered["magnitude"] <= selected_mag_range[1]) &
    (df_filtered["magnitude_category"].isin(selected_mag_cats)) &
    (df_filtered["depth_km"] >= selected_depth_range[0]) &
    (df_filtered["depth_km"] <= selected_depth_range[1]) &
    (df_filtered["depth_category"].isin(selected_depth_cats)) &
    (df_filtered["alert_level"].isin(selected_alerts)) &
    (df_filtered["event_type"].isin(selected_types))
]

if tsunami_opt == "Ya (1)":
    df_filtered = df_filtered[df_filtered["tsunami_flag"] == 1]
elif tsunami_opt == "Tidak (0)":
    df_filtered = df_filtered[df_filtered["tsunami_flag"] == 0]

# 4. KPI Summary Cards
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Event Terfilter", f"{len(df_filtered):,}", f"dari {len(df_events):,} total DB")
col2.metric("Rata-rata Magnitudo", f"{df_filtered['magnitude'].mean():.2f}" if not df_filtered.empty else "0.00")
col3.metric("Magnitudo Maksimum", f"{df_filtered['magnitude'].max():.2f}" if not df_filtered.empty else "0.00")
col4.metric("Rata-rata Kedalaman", f"{df_filtered['depth_km'].mean():.1f} km" if not df_filtered.empty else "0.0 km")
col5.metric("Event Berpotensi Tsunami", f"{int(df_filtered['tsunami_flag'].sum()):,}" if not df_filtered.empty else "0")

st.divider()

# 5. Tabs Analitik Multi-View
tab_overview, tab_map, tab_explorer, tab_audit = st.tabs([
    "📊 Analitik & Tren", "🗺️ Peta Episentrum", "📄 Data Explorer", "🛡️ Pipeline Audit & Quarantine"
])

with tab_overview:
    if df_filtered.empty:
        st.info("Tidak ada data yang sesuai dengan kombinasi filter.")
    else:
        # Time Series Harian
        daily_agg = df_filtered.groupby("event_date_utc").agg(
            event_count=("event_id", "count"),
            avg_mag=("magnitude", "mean")
        ).reset_index()
        fig_ts = px.line(daily_agg, x="event_date_utc", y="event_count", markers=True,
                         title="Tren Jumlah Gempa Harian (UTC)")
        st.plotly_chart(fig_ts, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            fig_mag = px.histogram(df_filtered, x="magnitude", color="magnitude_category",
                                   nbins=25, title="Distribusi Magnitudo & Kategori")
            st.plotly_chart(fig_mag, use_container_width=True)
        with c2:
            fig_depth = px.histogram(df_filtered, x="depth_km", color="depth_category",
                                     nbins=25, title="Distribusi Kedalaman (km) & Kategori")
            st.plotly_chart(fig_depth, use_container_width=True)

        # Top 15 Wilayah Paling Terdampak
        top_reg = df_filtered.groupby("region_extracted")["event_id"].count().reset_index(name="event_count")
        top_reg = top_reg.sort_values("event_count", ascending=False).head(15)
        fig_reg = px.bar(top_reg, x="event_count", y="region_extracted", orientation="h",
                         title="Top 15 Negara / Wilayah Paling Terdampak")
        fig_reg.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_reg, use_container_width=True)

with tab_map:
    if df_filtered.empty:
        st.info("Tidak ada data untuk dipetakan.")
    else:
        fig_map = px.scatter_mapbox(
            df_filtered,
            lat="latitude",
            lon="longitude",
            color="magnitude_category",
            size=df_filtered["magnitude"].clip(lower=0.5),
            hover_name="place_raw",
            hover_data=["event_time_utc", "magnitude", "depth_km", "depth_category", "tsunami_flag", "alert_level"],
            zoom=1,
            height=550,
            title="Peta Interaktif Episentrum Gempa"
        )
        fig_map.update_layout(mapbox_style="open-street-map")
        st.plotly_chart(fig_map, use_container_width=True)

with tab_explorer:
    search_q = st.text_input("Cari berdasarkan lokasi / ID event:")
    df_show = df_filtered.copy()
    if search_q:
        df_show = df_show[
            df_show["place_raw"].fillna("").str.contains(search_q, case=False) |
            df_show["event_id"].fillna("").str.contains(search_q, case=False)
        ]
    st.dataframe(df_show, use_container_width=True)

with tab_audit:
    st.subheader("Riwayat Eksekusi Pipeline (`pipeline_run_audit`)")
    st.dataframe(df_audit, use_container_width=True)

    st.subheader("Ringkasan Data Quarantine (`earthquake_quarantine`)")
    if df_quarantine.empty:
        st.success("Tidak ada record yang ditolak/di-quarantine pada run sejauh ini.")
    else:
        st.dataframe(df_quarantine, use_container_width=True)