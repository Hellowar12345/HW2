import sys
import io
import requests
import json
import urllib3

# 設定 stdout 為 UTF-8，避免 Windows 終端機 cp950 編碼問題
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# CWA 伺服器憑證缺少 Subject Key Identifier，跳過 SSL 驗證警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==================================================
# CWA 開放資料平臺 - 各地區一週天氣預報
# Dataset IDs for 7-day regional forecasts
# ==================================================

API_KEY = "CWA-C3D49702-79E1-4035-812F-EE485D61EEE3"
BASE_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"

REGIONS = {
    "北部":  "F-D0047-069",
    "中部":  "F-D0047-071",
    "南部":  "F-D0047-073",
    "東北部": "F-D0047-075",
    "東部":  "F-D0047-077",
    "東南部": "F-D0047-079",
}

def fetch_forecast(region_name: str, dataset_id: str) -> dict:
    """呼叫 CWA API 取得指定地區的一週天氣預報"""
    url = f"{BASE_URL}/{dataset_id}"
    params = {
        "Authorization": API_KEY,
        "format": "JSON",
    }

    print(f"[>>] 正在抓取「{region_name}」天氣預報 (dataset: {dataset_id})...")
    response = requests.get(url, params=params, timeout=30, verify=False)
    response.raise_for_status()  # 若 HTTP 狀態碼非 2xx，拋出例外
    return response.json()


def main():
    all_results = {}

    for region, dataset_id in REGIONS.items():
        try:
            data = fetch_forecast(region, dataset_id)
            all_results[region] = data
            print(f"[OK] 「{region}」抓取成功")
        except requests.exceptions.HTTPError as e:
            print(f"[ERR] 「{region}」HTTP 錯誤: {e}")
            all_results[region] = {"error": str(e)}
        except requests.exceptions.ConnectionError as e:
            print(f"[ERR] 「{region}」連線失敗: {e}")
            all_results[region] = {"error": str(e)}
        except requests.exceptions.Timeout:
            print(f"[ERR] 「{region}」請求逾時")
            all_results[region] = {"error": "Request timeout"}
        except Exception as e:
            print(f"[ERR] 「{region}」未知錯誤: {e}")
            all_results[region] = {"error": str(e)}

    # -----------------------------------------------
    # 印出完整 JSON（Pretty Print）
    # -----------------------------------------------
    print("\n" + "=" * 60)
    print("完整 JSON 輸出")
    print("=" * 60 + "\n")
    print(json.dumps(all_results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
