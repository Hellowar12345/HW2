import sys
import io
import requests
import json
import urllib3
import pandas as pd
from datetime import datetime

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
# Step 1: 抓取 API 資料
# ─────────────────────────────────────────────────────────
def fetch_forecast(dataset_id: str) -> dict:
    url    = f"{BASE_URL}/{dataset_id}"
    params = {"Authorization": API_KEY, "format": "JSON"}
    resp   = requests.get(url, params=params, timeout=30, verify=False)
    resp.raise_for_status()
    return resp.json()

# ─────────────────────────────────────────────────────────
# Step 2: 解析 JSON → list of dicts
# 策略：
#   優先使用 API 提供的「最高溫度」/「最低溫度」元素
#   若無，則從逐小時「溫度」按日期分組計算 min / max
# ─────────────────────────────────────────────────────────
def find_element(weather_elements: list, name: str):
    """在 WeatherElement list 中找到指定名稱的元素"""
    return next((e for e in weather_elements if e["ElementName"] == name), None)


def parse_minmax_from_element(elem, key: str) -> dict:
    """
    從 最高溫度/最低溫度 元素解析出 {日期: 溫度} dict
    時間格式：StartTime → 取日期部分
    """
    result = {}
    for t in elem.get("Time", []):
        start = t.get("StartTime") or t.get("DataTime", "")
        date  = start[:10]          # 取 "YYYY-MM-DD"
        vals  = t.get("ElementValue", [])
        if vals and key in vals[0]:
            result[date] = int(vals[0][key])
    return result


def parse_minmax_from_hourly(elem) -> dict:
    """
    從逐小時「溫度」按日期分組計算 min/max
    回傳 {日期: {"mint": x, "maxt": y}} dict
    """
    daily = {}
    for t in elem.get("Time", []):
        dt   = t.get("DataTime", "")
        date = dt[:10]
        vals = t.get("ElementValue", [])
        if vals and "Temperature" in vals[0]:
            temp = int(vals[0]["Temperature"])
            if date not in daily:
                daily[date] = {"mint": temp, "maxt": temp}
            else:
                daily[date]["mint"] = min(daily[date]["mint"], temp)
                daily[date]["maxt"] = max(daily[date]["maxt"], temp)
    return daily


def parse_region(region_name: str, raw: dict) -> list:
    """
    解析單一大區的 JSON，回傳 records list
    每筆格式：{"regionName", "locationName", "dataDate", "mint", "maxt"}
    """
    records = []
    try:
        locations = raw["records"]["Locations"][0]["Location"]
    except (KeyError, IndexError):
        print(f"[WARN] {region_name}: 無法取得 Location 資料")
        return records

    for loc in locations:
        loc_name = loc["LocationName"]
        elems    = loc.get("WeatherElement", [])

        # ── 嘗試取 API 提供的最高/最低溫度 ──
        maxt_elem = find_element(elems, "最高溫度")
        mint_elem = find_element(elems, "最低溫度")

        if maxt_elem and mint_elem:
            # 有專屬欄位：直接解析
            maxt_by_date = parse_minmax_from_element(maxt_elem, "MaxTemperature")
            mint_by_date = parse_minmax_from_element(mint_elem, "MinTemperature")
            all_dates = sorted(set(maxt_by_date) | set(mint_by_date))
            for date in all_dates:
                records.append({
                    "regionName":   region_name,
                    "locationName": loc_name,
                    "dataDate":     date,
                    "mint":         mint_by_date.get(date),
                    "maxt":         maxt_by_date.get(date),
                })
        else:
            # 沒有專屬欄位：從逐小時「溫度」計算
            temp_elem = find_element(elems, "溫度")
            if not temp_elem:
                continue
            daily = parse_minmax_from_hourly(temp_elem)
            for date, vals in sorted(daily.items()):
                records.append({
                    "regionName":   region_name,
                    "locationName": loc_name,
                    "dataDate":     date,
                    "mint":         vals["mint"],
                    "maxt":         vals["maxt"],
                })
    return records


# ─────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────
def main():
    all_records = []

    for region, dataset_id in REGIONS.items():
        print(f"[>>] 抓取「{region}」 (dataset: {dataset_id})...")
        try:
            raw     = fetch_forecast(dataset_id)
            records = parse_region(region, raw)
            all_records.extend(records)
            print(f"[OK] 「{region}」解析完成，共 {len(records)} 筆")
        except Exception as e:
            print(f"[ERR] 「{region}」失敗: {e}")

    # ── 轉成 DataFrame ──────────────────────────────────
    df = pd.DataFrame(all_records, columns=["regionName", "locationName", "dataDate", "mint", "maxt"])

    print("\n" + "=" * 60)
    print(f"DataFrame 總筆數：{len(df)}")
    print("=" * 60)
    print(df.to_string(index=False))

    # ── 同時用 json.dumps 印出前 20 筆 list ─────────────
    print("\n" + "=" * 60)
    print("JSON 格式（前 20 筆）")
    print("=" * 60)
    print(json.dumps(all_records[:20], ensure_ascii=False, indent=2))

    # ── 儲存 CSV ────────────────────────────────────────
    output_path = "weather_minmax.csv"
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"\n[SAVED] 已儲存至 {output_path}")


if __name__ == "__main__":
    main()
