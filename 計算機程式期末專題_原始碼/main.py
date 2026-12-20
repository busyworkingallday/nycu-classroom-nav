"""啟動空教室導航。

用法：python main.py          開視窗
      python main.py --smoke  不開視窗，把三個功能各跑一次就結束（結束碼 0 代表正常）
資料放在 data/。課表用 tools/fetch_timetable.py 從交大課程時間表抓，再用 tools/build_data.py 轉檔。
"""
import sys
from pathlib import Path

from src.loader import DATA_DIR, DataError, load_campus, load_shapes
from src.models import PERIODS
from src.service import Navigator

ROOT = Path(__file__).resolve().parent


def smoke(nav):
    """不開視窗，把三個功能各跑一次並印出結果。"""
    places = nav.places()
    origin = places[0][0]
    day, start = 1, PERIODS.index("1")
    rows = nav.free_rooms(day, start, 1, 1, origin=origin)
    print(f"F1：星期一第 1 節空教室 {len(rows)} 間")
    r = nav.nearest(origin, day, start, 1, 1)
    print("F2：" + (f"最近 {r.room.room_id}，{r.seconds:.0f} 秒，展開 {r.expanded}" if r else "沒有空教室"))
    stops = [n for n, _ in places[1:4]]
    for p in nav.plan_tour(origin, origin, stops):
        print(f"F3：{p.name} {p.cost:.0f} 秒 {p.ms:.2f} ms")


def main(argv):
    """讀資料，然後開視窗；有加 --smoke 就只跑一次檢查。"""
    try:
        nav = Navigator(load_campus(DATA_DIR))
    except DataError as e:
        print(f"資料有錯（data/）：{e}")
        return 1
    if "--smoke" in argv:
        smoke(nav)
        return 0
    from PyQt6.QtWidgets import QApplication
    from src.gui import MainWindow
    app = QApplication(sys.argv)
    win = MainWindow(nav, load_shapes())
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
