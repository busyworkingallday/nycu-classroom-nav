"""從交大課程時間表 timetable.nycu.edu.tw 抓一個學期的全部課程，存成 data/courses_raw.csv。

主程式不連網，也不會用到這支程式。抓完之後再跑 tools/build_data.py 轉成 rooms.csv、occupancy.csv。
用法：python tools/fetch_timetable.py 1151        （115 學年第 1 學期）
每次請求之間停 DELAY 秒，避免造成網站負擔。中途斷掉的話重跑一次，會從暫存接著抓。
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://timetable.nycu.edu.tw/?r=main/"
DELAY = 0.7
CACHE = ROOT / "tools" / "cache"


def post(action, data):
    """向課程網的一個介面送出請求，回傳 JSON。結果會存在 cache/，重跑時直接讀。"""
    key = action + "_" + "_".join(f"{k}={v}" for k, v in data.items())
    path = CACHE / (urllib.parse.quote(key, safe="")[:200] + ".json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(BASE + action, data=urllib.parse.urlencode(data).encode(),
                                 headers={"User-Agent": "Mozilla/5.0 (course project)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8")
            break
        except OSError as e:
            if attempt == 2:
                raise
            print("  重試：", e)
            time.sleep(5)
    time.sleep(DELAY)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return json.loads(body)


def as_keys(obj, field):
    """課程網有時回傳 dict（key 就是代碼），有時回傳 list，這裡統一處理。"""
    if isinstance(obj, dict):
        return list(obj)
    return [o[field] for o in obj or []]


def main(acysem):
    acy, sem = acysem[:-1], acysem[-1]
    base = {"acysem": acysem, "acysemend": acysem, "flang": "zh-tw"}
    deps = {}
    for ftype in as_keys(post("get_type", base), "uid"):
        for cat in as_keys(post("get_category", {**base, "ftype": ftype}), "uid"):
            colleges = post("get_college", {**base, "ftype": ftype, "fcategory": cat})
            for col in as_keys(colleges, "uid") or [""]:
                d = post("get_dep", {**base, "ftype": ftype, "fcategory": cat, "fcollege": col})
                for dep in as_keys(d, "uid"):
                    deps[dep] = True
    print(f"系所共 {len(deps)} 個")
    stars = {k: "**" for k in ("m_group", "m_grade", "m_class", "m_option", "m_crsname", "m_teaname",
                               "m_cos_id", "m_cos_code", "m_crstime", "m_crsoutline", "m_costype",
                               "m_selcampus")}
    courses = {}
    for i, dep in enumerate(deps, 1):
        res = post("get_cos_list", {"m_acy": acy, "m_sem": sem, "m_acyend": acy, "m_semend": sem,
                                    "m_dep_uid": dep, **stars})
        for block in (res.values() if isinstance(res, dict) else []):
            for group, items in block.items():
                if not isinstance(items, dict) or group in ("costype", "brief", "language"):
                    continue
                for cid, c in items.items():
                    if isinstance(c, dict) and "cos_time" in c:
                        courses[cid] = c  # 同一門課會出現在好幾個系所，用課程 id 去掉重複的
        if i % 20 == 0:
            print(f"  {i}/{len(deps)} 系所，目前 {len(courses)} 門課")
    out = ROOT / "data" / "courses_raw.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cos_id", "cos_cname", "cos_time", "num_limit", "reg_num"])
        for cid, c in courses.items():
            w.writerow([cid, c.get("cos_cname", ""), c.get("cos_time", ""),
                        c.get("num_limit", ""), c.get("reg_num", "")])
    print(f"共 {len(courses)} 門課 → {out.relative_to(ROOT)}（抓取日期 {time.strftime('%Y-%m-%d')}）")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "1151")
