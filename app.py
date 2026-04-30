"""
台灣一週氣溫預報 Web App
Left:  Folium 地圖 + 六大區 marker（顏色依平均溫度）
Right: 日期選單 → 表格（當日各區氣溫）+ 折線圖（所選地區一週趨勢）

部署說明：首次啟動時若 data.db 不存在，會自動從 CWA API 抓取資料並建立 DB。
"""

import sqlite3
import requests
import urllib3
import pandas as pd
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
import streamlit as st
from collections import defaultdict

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── CWA API 設定 ──────────────────────────────────────────
_API_KEY  = "CWA-C3D49702-79E1-4035-812F-EE485D61EEE3"
_BASE_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
_REGIONS  = {
    "北部":  "F-D0047-069",
    "中部":  "F-D0047-071",
    "南部":  "F-D0047-073",
    "東北部": "F-D0047-075",
    "東部":  "F-D0047-077",
    "東南部": "F-D0047-079",
}

# ── 自動初始化 DB（雲端部署用）────────────────────────────
def _fetch_json(dataset_id: str) -> dict:
    resp = requests.get(
        f"{_BASE_URL}/{dataset_id}",
        params={"Authorization": _API_KEY, "format": "JSON"},
        timeout=40, verify=False,
    )
    resp.raise_for_status()
    return resp.json()

def _find_elem(elements, name):
    return next((e for e in elements if e["ElementName"] == name), None)

def _parse_region(region_name, raw) -> list:
    daily = defaultdict(lambda: {"mint": 999, "maxt": -999})
    try:
        locations = raw["records"]["Locations"][0]["Location"]
    except (KeyError, IndexError):
        return []
    for loc in locations:
        elems = loc.get("WeatherElement", [])
        maxt_e = _find_elem(elems, "最高溫度")
        mint_e = _find_elem(elems, "最低溫度")
        if maxt_e and mint_e:
            for t in mint_e.get("Time", []):
                date = (t.get("StartTime") or t.get("DataTime", ""))[:10]
                v = t.get("ElementValue", [])
                if v and "MinTemperature" in v[0]:
                    daily[date]["mint"] = min(daily[date]["mint"], int(v[0]["MinTemperature"]))
            for t in maxt_e.get("Time", []):
                date = (t.get("StartTime") or t.get("DataTime", ""))[:10]
                v = t.get("ElementValue", [])
                if v and "MaxTemperature" in v[0]:
                    daily[date]["maxt"] = max(daily[date]["maxt"], int(v[0]["MaxTemperature"]))
        else:
            te = _find_elem(elems, "溫度")
            if not te:
                continue
            for t in te.get("Time", []):
                date = t.get("DataTime", "")[:10]
                v = t.get("ElementValue", [])
                if v and "Temperature" in v[0]:
                    val = int(v[0]["Temperature"])
                    daily[date]["mint"] = min(daily[date]["mint"], val)
                    daily[date]["maxt"] = max(daily[date]["maxt"], val)
    return [(region_name, d, a["mint"], a["maxt"]) for d, a in sorted(daily.items())]

def init_db_if_needed(db_path: str):
    """DB 不存在或無資料時，自動從 CWA API 抓取並寫入。"""
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS TemperatureForecasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                regionName TEXT NOT NULL,
                dataDate   TEXT NOT NULL,
                mint       INTEGER NOT NULL,
                maxt       INTEGER NOT NULL
            )
        """)
        count = conn.execute("SELECT COUNT(*) FROM TemperatureForecasts").fetchone()[0]
        if count > 0:
            return  # 已有資料，跳過

    # 開始抓資料
    placeholder = st.empty()
    all_rows = []
    for region, dataset_id in _REGIONS.items():
        placeholder.info(f"⏳ 首次啟動，正在從 CWA API 初始化資料庫… 抓取「{region}」中")
        try:
            raw  = _fetch_json(dataset_id)
            rows = _parse_region(region, raw)
            all_rows.extend(rows)
        except Exception as e:
            placeholder.warning(f"⚠️ 「{region}」抓取失敗：{e}")

    with sqlite3.connect(db_path) as conn:
        conn.executemany(
            "INSERT INTO TemperatureForecasts (regionName, dataDate, mint, maxt) VALUES (?,?,?,?)",
            all_rows,
        )
    placeholder.empty()

# ── 頁面設定 ──────────────────────────────────────────────
st.set_page_config(
    page_title="台灣一週氣溫預報",
    page_icon="🌤️",
    layout="wide",
)

# ── CSS ───────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Noto Sans TC', sans-serif; }

.hero-title {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    font-size: 2rem; font-weight: 700; margin-bottom: 0;
}
.hero-sub { color: #888; font-size: 0.88rem; margin-top: 0.1rem; margin-bottom: 0; }

div[data-testid="metric-container"] {
    background: linear-gradient(135deg, #1e1e2e, #2a2a40);
    border: 1px solid #3a3a5c; border-radius: 12px; padding: 12px 16px;
}
div[data-testid="metric-container"] label { color: #aaa !important; font-size: 0.78rem !important; }
div[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-size: 1.5rem !important; font-weight: 700 !important;
}

/* 圖例 */
.legend-box {
    background: rgba(255,255,255,0.92);
    border: 1px solid #d1d5db;
    border-radius: 10px; padding: 10px 14px;
    font-size: 0.82rem; line-height: 1.9;
    margin-top: 6px;
    color: #1f2937;
}
.legend-box b { color: #111827; }
.dot { display:inline-block; width:12px; height:12px;
       border-radius:50%; margin-right:6px; vertical-align:middle; }
</style>
""", unsafe_allow_html=True)

# ── 六大區座標（台灣中心點）────────────────────────────────
REGION_COORDS = {
    "北部":  (25.02, 121.53),
    "中部":  (24.15, 120.68),
    "南部":  (22.63, 120.30),
    "東北部": (24.85, 121.85),
    "東部":  (23.98, 121.60),
    "東南部": (22.75, 121.15),
}

DB_PATH = "data.db"

# 首次啟動時自動建立資料庫（本機已有 data.db 則略過）
init_db_if_needed(DB_PATH)

# ── 資料讀取 ──────────────────────────────────────────────
@st.cache_data
def load_all() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(
            "SELECT regionName, dataDate, mint, maxt FROM TemperatureForecasts ORDER BY dataDate",
            conn
        )
    df["dataDate"] = pd.to_datetime(df["dataDate"])
    df["avg_temp"] = (df["mint"] + df["maxt"]) / 2
    return df

def temp_color(avg: float) -> str:
    if avg < 20:   return "blue"
    if avg < 25:   return "green"
    if avg < 30:   return "orange"
    return "red"

def temp_label(avg: float) -> str:
    if avg < 20:   return "🔵 偏涼 (<20°C)"
    if avg < 25:   return "🟢 舒適 (20-25°C)"
    if avg < 30:   return "🟡 溫暖 (25-30°C)"
    return "🔴 炎熱 (>30°C)"

# ── 主程式 ────────────────────────────────────────────────
df_all = load_all()
dates  = sorted(df_all["dataDate"].dt.date.unique())

# ── Header ────────────────────────────────────────────────
st.markdown('<p class="hero-title">🌤️ 台灣一週氣溫預報</p>', unsafe_allow_html=True)
st.markdown('<p class="hero-sub">資料來源：中央氣象署 CWA 開放資料平臺 | 從 SQLite data.db 讀取</p>', unsafe_allow_html=True)
st.divider()

# ── 兩欄佈局 ─────────────────────────────────────────────
col_map, col_right = st.columns([1.1, 1.4], gap="large")

# ════════════════════════════════════════════════════════
# 左欄：Folium 地圖
# ════════════════════════════════════════════════════════
with col_map:
    st.markdown("#### 🗺️ 台灣六大區氣溫地圖")

    # 日期選單（地圖用）
    sel_date = st.selectbox(
        "📅 選擇日期（地圖顏色）",
        dates,
        format_func=lambda d: d.strftime("%Y-%m-%d (%a)"),
        key="map_date",
    )

    # 當日各區資料
    df_day = df_all[df_all["dataDate"].dt.date == sel_date].copy()

    # 建立 Folium 地圖
    m = folium.Map(
        location=[23.8, 121.0],
        zoom_start=7,
        tiles="OpenStreetMap",
        width="100%",
    )

    for _, row in df_day.iterrows():
        region = row["regionName"]
        if region not in REGION_COORDS:
            continue
        lat, lon = REGION_COORDS[region]
        avg   = row["avg_temp"]
        color = temp_color(avg)
        mint_val = int(row["mint"])
        maxt_val = int(row["maxt"])

        # CSS 色彩對應
        css_colors = {
            "blue":   ("#3b82f6", "#eff6ff"),
            "green":  ("#22c55e", "#f0fdf4"),
            "orange": ("#f97316", "#fff7ed"),
            "red":    ("#ef4444", "#fef2f2"),
        }
        border_c, bg_c = css_colors[color]

        popup_html = f"""
        <div style="font-family:'Noto Sans TC',sans-serif;min-width:150px">
          <b style="font-size:1rem">{region}</b><br>
          <span style="color:#666">{sel_date.strftime('%Y-%m-%d')}</span>
          <hr style="margin:4px 0">
          🧊 最低溫：<b style="color:#3b82f6">{mint_val} °C</b><br>
          🔥 最高溫：<b style="color:#ef4444">{maxt_val} °C</b><br>
          📊 平均溫：<b>{avg:.1f} °C</b><br>
          <span style="color:{border_c};font-weight:600">{temp_label(avg)}</span>
        </div>
        """

        # 卡片式 DivIcon marker
        card_html = f"""
        <div style="
            background: {bg_c};
            border: 2.5px solid {border_c};
            border-radius: 9px;
            padding: 5px 9px;
            font-family: 'Noto Sans TC', sans-serif;
            font-size: 12px;
            white-space: nowrap;
            box-shadow: 2px 3px 8px rgba(0,0,0,0.25);
            text-align: center;
            line-height: 1.5;
        ">
            <div style="font-weight:700;color:#1f2937;font-size:13px">{region}</div>
            <div>
                <span style="color:#ef4444;font-weight:600">▲{maxt_val}°</span>
                &nbsp;
                <span style="color:#3b82f6;font-weight:600">▼{mint_val}°</span>
            </div>
        </div>
        """

        folium.Marker(
            location=[lat, lon],
            icon=folium.DivIcon(
                html=card_html,
                icon_size=(90, 52),
                icon_anchor=(45, 26),
            ),
            popup=folium.Popup(popup_html, max_width=210),
            tooltip=f"{region}｜▲{maxt_val}° ▼{mint_val}°｜均溫 {avg:.1f}°C",
        ).add_to(m)

    st_folium(m, height=490, use_container_width=True)

    # 圖例
    st.markdown("""
    <div class="legend-box">
      <b>溫度色票</b><br>
      <span class="dot" style="background:#3b82f6"></span>藍色：&lt; 20°C（偏涼）<br>
      <span class="dot" style="background:#22c55e"></span>綠色：20–25°C（舒適）<br>
      <span class="dot" style="background:#f97316"></span>橘色：25–30°C（溫暖）<br>
      <span class="dot" style="background:#ef4444"></span>紅色：&gt; 30°C（炎熱）
    </div>
    """, unsafe_allow_html=True)

# ════════════════════════════════════════════════════════
# 右欄：表格 + 折線圖
# ════════════════════════════════════════════════════════
with col_right:

    # ── 當日所有地區表格 ──────────────────────────────────
    st.markdown(f"#### 📋 {sel_date.strftime('%Y-%m-%d')} 各地區氣溫")

    tbl = df_day[["regionName", "mint", "maxt", "avg_temp"]].copy()
    tbl.columns = ["地區", "最低溫 (°C)", "最高溫 (°C)", "平均溫 (°C)"]
    tbl["平均溫 (°C)"] = tbl["平均溫 (°C)"].round(1)
    tbl = tbl.sort_values("平均溫 (°C)", ascending=False).reset_index(drop=True)
    tbl.index += 1

    st.dataframe(
        tbl,
        use_container_width=True,
        height=252,
        column_config={
            "地區":        st.column_config.TextColumn("📍 地區"),
            "最低溫 (°C)": st.column_config.NumberColumn("🧊 最低溫", format="%d °C"),
            "最高溫 (°C)": st.column_config.NumberColumn("🔥 最高溫", format="%d °C"),
            "平均溫 (°C)": st.column_config.NumberColumn("📊 平均溫", format="%.1f °C"),
        },
    )

    st.divider()

    # ── 地區選單 → 一週折線圖 ─────────────────────────────
    regions = sorted(df_all["regionName"].unique())
    sel_region = st.selectbox(
        "📍 選擇地區（折線圖）",
        regions,
        index=regions.index("中部") if "中部" in regions else 0,
        key="chart_region",
    )

    df_week = df_all[df_all["regionName"] == sel_region].sort_values("dataDate")
    date_labels = df_week["dataDate"].dt.strftime("%m/%d\n(%a)")

    # Metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🧊 週間最低", f"{int(df_week['mint'].min())} °C")
    m2.metric("🔥 週間最高", f"{int(df_week['maxt'].max())} °C")
    m3.metric("📉 平均最低", f"{df_week['mint'].mean():.1f} °C")
    m4.metric("📈 平均最高", f"{df_week['maxt'].mean():.1f} °C")

    # Plotly 折線圖
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=date_labels, y=df_week["maxt"],
        name="最高溫", mode="lines+markers+text",
        text=[f"{v}°" for v in df_week["maxt"].astype(int)],
        textposition="top center",
        line=dict(color="#f97316", width=3),
        marker=dict(size=9, color="#f97316", line=dict(color="white", width=2)),
    ))

    fig.add_trace(go.Scatter(
        x=date_labels, y=df_week["mint"],
        name="最低溫", mode="lines+markers+text",
        text=[f"{v}°" for v in df_week["mint"].astype(int)],
        textposition="bottom center",
        line=dict(color="#60a5fa", width=3),
        marker=dict(size=9, color="#60a5fa", line=dict(color="white", width=2)),
        fill="tonexty", fillcolor="rgba(99,102,241,0.09)",
    ))

    # 高亮選取日期的垂直線
    sel_label = pd.Timestamp(sel_date).strftime("%m/%d\n(%a)")
    if sel_label in date_labels.values:
        fig.add_vline(
            x=sel_label,
            line_dash="dot", line_color="rgba(200,200,255,0.5)", line_width=2,
        )

    fig.update_layout(
        title=dict(text=f"{sel_region} 一週氣溫趨勢", font=dict(size=14, color="#ccc")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Noto Sans TC, sans-serif", color="#ccc"),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            bgcolor="rgba(30,30,46,0.7)", bordercolor="#3a3a5c", borderwidth=1,
        ),
        yaxis=dict(title="溫度 (°C)", gridcolor="#2a2a40", zeroline=False),
        xaxis=dict(gridcolor="#2a2a40"),
        margin=dict(l=10, r=10, t=50, b=10),
        hovermode="x unified",
        height=310,
    )
    st.plotly_chart(fig, use_container_width=True)

st.caption("點擊地圖上的 marker 可查看詳細溫度資訊 | 資料每次執行 store_weather.py 後更新")
