"""
HW2-3: 將 CWA 一週天氣預報氣溫資料存入 SQLite3
- 從 API 抓取北部/中部/南部/東北部/東部/東南部一週預報
- 聚合：每大區每日取 min(mint) / max(maxt)
- 建立 data.db → TemperatureForecasts 資料表
- INSERT 資料後執行兩個查詢
"""

import sys
import io
import sqlite3
import requests
import urllib3
from collections import defaultdict

# ── 編碼 & SSL 設定 ──────────────────────────────────────
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── API 設定 ─────────────────────────────────────────────
API_KEY  = "CWA-C3D49702-79E1-4035-812F-EE485D61EEE3"
BASE_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"

REGIONS = {
    "北部":  "F-D0047-069",
    "中部":  "F-D0047-071",
    "南部":  "F-D0047-073",
    "東北部": "F-D0047-075",
    "東部":  "F-D0047-077",
    "東南部": "F-D0047-079",
}

# ─────────────────────────────────────────────────────────
# Step 1: 抓取 & 解析 → 聚合成 (regionName, dataDate, mint, maxt)
# ─────────────────────────────────────────────────────────
def fetch_json(dataset_id: str) -> dict:
    url    = f"{BASE_URL}/{dataset_id}"
    params = {"Authorization": API_KEY, "format": "JSON"}
    resp   = requests.get(url, params=params, timeout=30, verify=False)
    resp.raise_for_status()
    return resp.json()


def find_elem(elements: list, name: str):
    return next((e for e in elements if e["ElementName"] == name), None)


def parse_and_aggregate(region_name: str, raw: dict) -> list:
    """
    解析 JSON，按 (region, date) 聚合：
      mint = min(所有鄉鎮當日最低溫)
      maxt = max(所有鄉鎮當日最高溫)
    回傳 list of (regionName, dataDate, mint, maxt)
    """
    # daily_agg[(date)] = {"mint": ..., "maxt": ...}
    daily_agg = defaultdict(lambda: {"mint": 999, "maxt": -999})

    try:
        locations = raw["records"]["Locations"][0]["Location"]
    except (KeyError, IndexError):
        return []

    for loc in locations:
        elems = loc.get("WeatherElement", [])

        # ── 優先使用 API 的最高/最低溫度元素 ──
        maxt_elem = find_elem(elems, "最高溫度")
        mint_elem = find_elem(elems, "最低溫度")

        if maxt_elem and mint_elem:
            for t in mint_elem.get("Time", []):
                date = (t.get("StartTime") or t.get("DataTime", ""))[:10]
                vals = t.get("ElementValue", [])
                if vals and "MinTemperature" in vals[0]:
                    v = int(vals[0]["MinTemperature"])
                    daily_agg[date]["mint"] = min(daily_agg[date]["mint"], v)

            for t in maxt_elem.get("Time", []):
                date = (t.get("StartTime") or t.get("DataTime", ""))[:10]
                vals = t.get("ElementValue", [])
                if vals and "MaxTemperature" in vals[0]:
                    v = int(vals[0]["MaxTemperature"])
                    daily_agg[date]["maxt"] = max(daily_agg[date]["maxt"], v)

        else:
            # ── 從逐小時「溫度」計算 ──
            temp_elem = find_elem(elems, "溫度")
            if not temp_elem:
                continue
            for t in temp_elem.get("Time", []):
                date = t.get("DataTime", "")[:10]
                vals = t.get("ElementValue", [])
                if vals and "Temperature" in vals[0]:
                    v = int(vals[0]["Temperature"])
                    daily_agg[date]["mint"] = min(daily_agg[date]["mint"], v)
                    daily_agg[date]["maxt"] = max(daily_agg[date]["maxt"], v)

    return [
        (region_name, date, agg["mint"], agg["maxt"])
        for date, agg in sorted(daily_agg.items())
    ]


# ─────────────────────────────────────────────────────────
# Step 2: 建立 SQLite DB & Table
# ─────────────────────────────────────────────────────────
DB_PATH = "data.db"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS TemperatureForecasts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    regionName TEXT    NOT NULL,
    dataDate   TEXT    NOT NULL,
    mint       INTEGER NOT NULL,
    maxt       INTEGER NOT NULL
);
"""

INSERT_SQL = """
INSERT INTO TemperatureForecasts (regionName, dataDate, mint, maxt)
VALUES (?, ?, ?, ?);
"""

# ─────────────────────────────────────────────────────────
# Step 3: 查詢
# ─────────────────────────────────────────────────────────
def print_table(cursor, title: str):
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    print(f"\n{'=' * 55}")
    print(f"  {title}")
    print(f"{'=' * 55}")
    header = f"{'id':>4}  {'regionName':<8}  {'dataDate':<12}  {'mint':>4}  {'maxt':>4}"
    if cols == ["regionName"]:
        header = f"  {'regionName'}"
    print(header)
    print("-" * 55)
    for row in rows:
        if len(row) == 1:
            print(f"  {row[0]}")
        else:
            print(f"{row[0]:>4}  {row[1]:<8}  {row[2]:<12}  {row[3]:>4}  {row[4]:>4}")
    print(f"  共 {len(rows)} 筆")


# ─────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────
def main():
    # ── 抓取並解析資料 ──
    all_rows = []
    for region, dataset_id in REGIONS.items():
        print(f"[>>] 抓取「{region}」 (dataset: {dataset_id})...")
        try:
            raw  = fetch_json(dataset_id)
            rows = parse_and_aggregate(region, raw)
            all_rows.extend(rows)
            print(f"[OK] 「{region}」解析完成，{len(rows)} 筆")
        except Exception as e:
            print(f"[ERR] 「{region}」失敗: {e}")

    # ── 建立 DB & Table ──
    print(f"\n[DB] 連線 {DB_PATH} ...")
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    cur.execute("DROP TABLE IF EXISTS TemperatureForecasts")  # 重跑時清空
    cur.execute(CREATE_TABLE_SQL)
    print(f"[DB] Table TemperatureForecasts 建立完成")

    # ── INSERT ──
    cur.executemany(INSERT_SQL, all_rows)
    conn.commit()
    print(f"[DB] 成功 INSERT {len(all_rows)} 筆資料")

    # ─────────────────────────────────────────────────────
    # 查詢 1: 列出所有地區名稱（DISTINCT）
    # ─────────────────────────────────────────────────────
    cur.execute("SELECT DISTINCT regionName FROM TemperatureForecasts ORDER BY regionName;")
    print_table(cur, "查詢 1：所有地區名稱")

    # ─────────────────────────────────────────────────────
    # 查詢 2: 查詢「中部」的氣溫資料
    # ─────────────────────────────────────────────────────
    cur.execute("""
        SELECT id, regionName, dataDate, mint, maxt
        FROM   TemperatureForecasts
        WHERE  regionName = '中部'
        ORDER  BY dataDate;
    """)
    print_table(cur, "查詢 2：中部 一週氣溫資料")

    conn.close()
    print(f"\n[DONE] 資料庫已關閉，檔案位於 {DB_PATH}")


if __name__ == "__main__":
    main()
