import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QMessageBox
    HAS_QT = True
except ImportError:
    HAS_QT = False

from main import ROOT
from src.loader import load_campus, load_shapes
from src.models import PERIODS
from src.service import Navigator


@unittest.skipUnless(HAS_QT, "沒裝 PyQt6")
class TestGuiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.gui import MainWindow
        cls.app = QApplication.instance() or QApplication([])
        QMessageBox.warning = staticmethod(lambda *a, **k: None)  # 測試時不要跳出對話框
        cls.win = MainWindow(Navigator(load_campus(ROOT / "data")), load_shapes(ROOT / "data"))
        cls.win.show()

    def test_f1_f2(self):
        q = self.win.query
        q.start.setCurrentIndex(PERIODS.index("3"))
        q.pick(q.origin.itemData(3))  # 在地圖上點一棟大樓，會設成出發點並查詢
        self.assertGreater(q.results.count(), 0)
        self.assertTrue(q.map.route)
        self.assertIn("提早停止的 Dijkstra", q.info.text())
        q.results.setCurrentRow(q.results.count() - 1)  # 點清單最後一間，改畫走到它的路線
        self.assertEqual(q.map.route[-1], q.rows[-1][0].node_id)
        q.order.setCurrentIndex(1)  # 換成「可以用最久」
        until = [u for _, _, u in q.rows]
        self.assertEqual(until, sorted(until, reverse=True))
        q.set_now()
        q.map.grab()  # 實際畫一次地圖，確認不會出錯

    def test_f3(self):
        t = self.win.tour
        for i in (1, 5, 9):
            t.stops.item(i).setCheckState(Qt.CheckState.Checked)
        t.run()
        self.assertEqual(t.table.rowCount(), 3)
        self.assertTrue(t.map.route)
        t.map.grab()

    def test_f3_with_restaurant(self):
        t = self.win.tour
        for i in range(t.stops.count()):
            t.stops.item(i).setCheckState(Qt.CheckState.Unchecked)
        t.pick("第二餐廳")  # 在地圖上點餐廳，會把它勾選起來
        t.pick("BLD_HA")
        t.run()
        self.assertIn("第二餐廳", t.table.item(0, 1).text())
        self.assertIn("第二餐廳", t.map.free_count)  # 地圖上要標出第幾站
        t.map.grab()

    def test_bench_tab_and_window_size(self):
        self.win.bench.grab()
        self.assertGreaterEqual(self.win.font().pointSize(), 14)
        self.assertEqual((self.win.width(), self.win.height()), (1280, 720))


if __name__ == "__main__":
    unittest.main()
