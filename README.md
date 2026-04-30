# 台灣一週氣溫預報 Web App

## 專案說明
使用 Streamlit + CWA 開放資料 API 製作的台灣六大地區一週氣溫預報 Web App。

### 功能
- 🗺️ Folium 互動地圖，marker 依平均溫度顯示色彩
- 📅 日期選單控制地圖顏色與當日表格
- 📊 Plotly 折線圖顯示各地區一週最高/最低溫趨勢
- 🗄️ 資料儲存於 SQLite（首次啟動自動從 CWA API 抓取）

## 本機執行

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 部署到 Streamlit Community Cloud

1. 推上 GitHub（見下方步驟）
2. 前往 https://share.streamlit.io 登入
3. 點選 **New app** → 選擇 GitHub repo
4. Main file path 填 `app.py`
5. 點 **Deploy!**

## 檔案說明

| 檔案 | 說明 |
|------|------|
| `app.py` | Streamlit 主程式 |
| `requirements.txt` | Python 套件清單 |
| `fetch_weather.py` | HW2-1：原始 API 呼叫 |
| `parse_weather.py` | HW2-2：解析 DataFrame |
| `store_weather.py` | HW2-3：存入 SQLite |
| `data.db` | SQLite 資料庫（gitignore 可選） |

## 資料來源
中央氣象署 CWA 開放資料平臺  
https://opendata.cwa.gov.tw
