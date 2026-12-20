import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shutil
import tempfile
import unittest

from src.loader import DataError, load_campus
from src.models import PERIODS
from src.service import Navigator

MINI = Path(__file__).resolve().parent / "fixtures" / "mini"
P1 = PERIODS.index("1")


class TestService(unittest.TestCase):
    def setUp(self):
        self.campus = load_campus(MINI)
        self.nav = Navigator(self.campus)

    def test_loader(self):
        self.assertEqual(set(self.campus.rooms), {"R101", "R102", "R201"})
        self.assertEqual(self.campus.buildings["A"].floors, 2)
        self.assertTrue(self.campus.rooms["R102"].capacity_estimated)
        # R102 第 1-4 節和第 3-n 節的課重疊，要合併成一段
        self.assertEqual(self.campus.timetable.slots("R102"), [(P1, PERIODS.index("n"))])
        self.assertFalse(self.campus.timetable.is_free("R101", 1, P1, 1))

    def test_f1(self):
        r = self.nav.free_rooms(1, P1, 2, 20, origin="A1_h1")
        self.assertEqual([(room.room_id, s) for room, s, _ in r], [("R201", 59)])
        r = self.nav.free_rooms(1, PERIODS.index("5"), 1, 20, origin="A1_h1")
        self.assertEqual([(room.room_id, s) for room, s, _ in r], [("R101", 10), ("R102", 28), ("R201", 59)])
        self.assertEqual([s for _, s, _ in self.nav.free_rooms(1, P1, 2, 20)], [None])

    def test_free_until_and_order(self):
        # 星期二從第 y 節開始查：R201 第 5 節有課，R101、R102 星期二整天沒課
        y = PERIODS.index("y")
        r = self.nav.free_rooms(2, y, 1, 20, origin="A1_h1")
        self.assertEqual([(x.room_id, u) for x, _, u in r],
                         [("R101", len(PERIODS)), ("R102", len(PERIODS)), ("R201", PERIODS.index("5"))])
        r = self.nav.free_rooms(2, y, 1, 20, origin="A2_r201", order="long")
        # R101 和 R102 都整天沒課，一樣久，所以照距離排，R102 比較近
        self.assertEqual([x.room_id for x, _, _ in r], ["R102", "R101", "R201"])
        with self.assertRaises(ValueError):
            self.nav.free_rooms(2, y, 1, 20, order="far")

    def test_route_and_label(self):
        best, exp = self.nav.route("A1_h1", "A2_r201")
        self.assertEqual(best.cost, 59)
        self.assertEqual(len(exp), 3)
        self.assertEqual(self.nav.label("A2_r201"), "R201")
        self.assertEqual([n for n, _ in self.nav.places()], ["A1_r101", "A1_r102", "A2_r201"])

    def test_f2(self):
        r = self.nav.nearest("A1_h1", 1, P1, 2, 20)
        self.assertEqual((r.room.room_id, r.seconds), ("R201", 59))
        self.assertEqual(r.path, ["A1_h1", "A1_st", "A2_st", "A2_r201"])
        self.assertEqual(set(r.expanded), {"Dijkstra(heap)", "Dijkstra(list)", "A*"})
        here = self.nav.nearest("A2_r201", 1, P1, 1, 1)
        self.assertEqual((here.room.room_id, here.seconds, here.path), ("R201", 0, ["A2_r201"]))
        self.assertIsNone(self.nav.nearest("A1_h1", 1, P1, 1, 999))

    def test_f3(self):
        plans = self.nav.plan_tour("A1_h1", "A1_h1", ["A1_r102", "A2_r201", "A1_r102", "A1_h1"])
        self.assertEqual([p.name for p in plans], ["暴力列舉", "貪婪法", "Held-Karp"])
        best = plans[2]
        self.assertEqual(best.cost, 28 + 47 + 59)  # 手算：h1 到 r102 是 28 秒，r102 經樓梯到 r201 是 8+30+9 秒，r201 回 h1 是 59 秒
        self.assertEqual(len(best.legs), 3)
        self.assertEqual(best.legs[0][0], "A1_h1")
        self.assertEqual(best.legs[-1][-1], "A1_h1")

    def test_errors_do_not_crash(self):
        with self.assertRaises(ValueError):
            self.nav.free_rooms(1, len(PERIODS) - 1, 2, 1)
        with self.assertRaises(ValueError):
            self.nav.nearest("nowhere", 1, 0, 1, 1)
        with self.assertRaises(ValueError):
            self.nav.plan_tour("A1_h1", "A1_st", ["A1_r101"])
        with self.assertRaises(ValueError):
            self.nav.nearest("A1_h1", 1, 0, 1, 1, finder="BFS")

    def bad_data(self, file, extra_row, pattern, more=()):
        """複製一份小地圖資料，在 file 最後加一列有問題的資料，確認讀檔時會丟 DataError。more 是其他要先加進去的列。"""
        d = Path(tempfile.mkdtemp())
        try:
            for f in MINI.iterdir():
                shutil.copy(f, d)
            for name, row in tuple(more) + ((file, extra_row),):
                with open(d / name, "a", encoding="utf-8") as f:
                    f.write(row + "\n")
            with self.assertRaisesRegex(DataError, pattern):
                load_campus(d)
        finally:
            shutil.rmtree(d)

    def test_loader_cross_checks(self):
        self.bad_data("rooms.csv", "R101,A,1,10,A1_st,0", "第 5 列.*重複")
        self.bad_data("rooms.csv", "R999,A,1,10,ZZ,0", "第 5 列.*不在 nodes")
        self.bad_data("rooms.csv", "R999,A,1,10,A1_st,0", "第 5 列.*kind")
        self.bad_data("rooms.csv", "R999,A,1,10,A1_r101,0", "第 5 列.*別間教室")
        self.bad_data("rooms.csv", "R999,B,2,10,A2_r9,0", "第 5 列.*對不上",
                      more=[("nodes.csv", "A2_r9,A,2,25,10,room"), ("edges.csv", "A2_r9,A2_r201,5")])
        self.bad_data("rooms.csv", "R999,A,1,10,A1_r101,true", "第 5 列.*capacity_estimated")
        self.bad_data("occupancy.csv", "R999,1,1,1,不存在", "第 6 列.*不在 rooms")
        self.bad_data("occupancy.csv", "R101,3", "第 6 列")
        self.bad_data("edges.csv", "A1_h1,A2_r201,nan", "第 8 列")

    def test_service_edges(self):
        r = self.nav.free_rooms(1, PERIODS.index("5"), 1, 20, building="B")
        self.assertEqual(r, [])
        g = self.campus.graph
        for i in range(3):  # 湊出 9 個不同的中間地點（超過上限 8 個）
            g.add_node(f"extra{i}", "A", 1, 0, 0, "poi")
            g.add_edge(f"extra{i}", "A1_h1", 1)
        stops = [n for n in g.nodes() if n not in ("A1_h1", "A2_r201")]
        self.assertEqual(len(stops), 7)
        plans = self.nav.plan_tour("A1_h1", "A2_r201", stops + ["A2_r201"])  # 終點也被勾在中間地點裡時，要自動去掉
        self.assertEqual(len(plans[2].order), 7)
        self.assertNotIn("A2_r201", plans[2].order)
        g.add_node("extra3", "A", 1, 0, 0, "poi")
        g.add_edge("extra3", "A1_h1", 1)
        g.add_node("extra4", "A", 1, 0, 0, "poi")
        g.add_edge("extra4", "A1_h1", 1)
        stops = [n for n in g.nodes() if n not in ("A1_h1", "A2_r201")]
        self.assertEqual(len(stops), 9)
        with self.assertRaisesRegex(ValueError, "2-8"):
            self.nav.plan_tour("A1_h1", "A2_r201", stops)

    def test_bad_period_code(self):
        d = Path(tempfile.mkdtemp())
        try:
            for f in MINI.iterdir():
                shutil.copy(f, d)
            with open(d / "occupancy.csv", "a", encoding="utf-8") as f:
                f.write("R101,3,Q,Q,打錯\n")
            with self.assertRaisesRegex(DataError, "第 6 列.*Q"):
                load_campus(d)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
