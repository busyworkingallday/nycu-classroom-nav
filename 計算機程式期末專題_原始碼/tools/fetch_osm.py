"""從 OpenStreetMap（Overpass API）抓光復校區的大樓輪廓和道路，存成 data/osm_campus.json。

主程式不連網；tools/build_data.py 會用這份檔案建出沿著真實道路走的地圖，以及畫地圖用的形狀。
資料授權：© OpenStreetMap contributors，ODbL。
用法：python tools/fetch_osm.py
"""
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BBOX = "24.7815,120.9925,24.7925,121.0035"  # 範圍：南、西、北、東
QUERY = f'[out:json][timeout:90];(way["building"]({BBOX});way["highway"]({BBOX}););out geom tags;'


def main():
    req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                 data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                 headers={"User-Agent": "course-project/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read()
    out = ROOT / "data" / "osm_campus.json"
    out.write_bytes(body)
    print(f"{len(body) // 1024} KB → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
