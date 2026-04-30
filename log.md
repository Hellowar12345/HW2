# 台灣一週氣溫預報專案 - 開發日誌 (Prompt Log)

以下紀錄了今天專案開發過程中，所輸入的各階段 Prompt 要求與進度：

## 1. 抓取 API 資料 (HW2-1)
**Prompt:**
> 請幫我用 Python 使用 requests 套件呼叫 CWA API https://opendata.cwa.gov.tw/api/v1/rest/datastore
> 我要抓台灣北部、中部、南部、東北部、東部、東南部的一週天氣預報資料（JSON 格式）
> 我的 API 金鑰是：CWA-C3D49702-79E1-4035-812F-EE485D61EEE3
> 
> 請幫我：
> 1. 呼叫 API
> 2. 印出完整 JSON（用 json.dumps pretty print）

## 2. 釐清 JSON 資料結構
**Prompt:**
> 請幫我整理 JSON 結構，告訴我：
> 1. 哪裡是地區名稱
> 2. 哪裡是時間
> 3. 哪裡是溫度資料

## 3. 解析 JSON 資料 (HW2-2)
**Prompt:**
> HW2-2: 請幫我從剛剛的 JSON 資料中解析出：
> 
> 1. 地區名稱 (regionName)
> 2. 日期時間 (dataDate)
> 3. 最低溫 (mint)
> 4. 最高溫 (maxt)
> 
> 請輸出成 Python list 或 pandas DataFrame
> 並用 json.dumps 或 print 顯示解析結果

## 4. 存入 SQLite 資料庫 (HW2-3)
**Prompt:**
> HW2-3: 請幫我把剛剛的氣溫資料存進 SQLite3 資料庫
> 
> 需求：
> 1. 建立 data.db
> 2. 建立 Table: TemperatureForecasts
>    欄位：
>    - id (primary key)
>    - regionName
>    - dataDate
>    - mint
>    - maxt
> 
> 3. 將資料 insert 進去
> 4. 幫我寫查詢：
>    - 列出所有地區名稱
>    - 查詢「中部」的氣溫資料
> 
> 請給我完整 Python 程式碼（含 create table + insert + select）

## 5. 建立 Streamlit Web App (HW2-4)
**Prompt:**
> HW2-4: 請幫我用 Streamlit 做一個氣溫預報 Web App
> 
> 需求：
> 1. 從 SQLite 讀資料（不能直接用 CSV）
> 2. 做一個下拉選單選擇地區
> 3. 顯示該地區一週氣溫
> 
> 顯示方式：
> - 折線圖（最高 / 最低溫）
> - 表格
> 
> 請給我完整 app.py

## 6. 優化網頁 UI (地圖與排版)
**Prompt:**
> 我想優化 UI：
> 
> 1. 使用 Streamlit columns 做 left-right layout
> 2. 左邊放台灣地圖（用 folium）
> 3. 地圖上標記六大區域
> 4. 用顏色表示平均溫度：
>    - 藍 <20
>    - 綠 20-25
>    - 黃 25-30
>    - 紅 >30
> 5. 點 marker 要顯示：
>    - 地區名稱
>    - 溫度資訊
> 6. 右邊放：
>    - 日期選單
>    - 表格 + 折線圖
> 
> 請幫我整合成完整 Streamlit app

## 7. UI 微調反饋
**Prompt:**
> 這部分背景亮一點
> 不然文字看不到
> 還有台灣地圖我希望長這樣 (附上截圖)

## 8. 雲端部署需求
**Prompt:**
> 你能把它弄成網站 方便之後我們教授demo?

## 9. 透過 GitHub 部署
**Prompt:**
> 好像要先deploy我得東西到github
> 我建一個你幫我Push
> https://github.com/Hellowar12345/HW2

## 10. 產出日誌
**Prompt:**
> ok了 最後能否產出log.md說明我今天要求了甚麼(輸入那些prompt)
