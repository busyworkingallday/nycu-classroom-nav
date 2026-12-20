"""PyQt6 視窗介面：空教室查詢、多站行程、效能比較三個分頁，以及畫校園地圖的 MapView。功能都透過 Navigator 呼叫。"""
import csv
import math
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QScrollArea,
                             QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                             QWidget)

from .models import PERIOD_TIMES, PERIODS, current_period
from .pathfinding import FINDERS
from .graph import WALK_SPEED_NORMAL as WALK_SPEED

RESULTS = Path(__file__).resolve().parent.parent / "results"
DAYS = ("一", "二", "三", "四", "五", "六", "日")
FONT_PT = 14  # 字至少 14 pt，錄影時才看得清楚

FONT_FAMILY = "PingFang TC"
# 地圖配色：地面淺灰綠、道路白色、一般建築灰色、教學大樓藍灰色；綠色是有空教室，橘色是路線，深藍色是你的位置
C_GROUND, C_ROAD, C_ROAD_EDGE, C_STEPS = QColor("#e9ede4"), QColor("#ffffff"), QColor("#cfd5c9"), QColor("#b6bcb0")
C_OTHER, C_OTHER_EDGE = QColor("#dcd9d1"), QColor("#c9c5bb")
C_TEACH, C_TEACH_EDGE = QColor("#c9d3dd"), QColor("#8396aa")
C_FREE, C_FREE_FILL = QColor("#2f8f5b"), QColor("#cfeadb")
C_ROUTE, C_ACCENT = QColor("#e4572e"), QColor("#1f4e79")
C_INK, C_MUTED, C_POI = QColor("#23313f"), QColor("#5b6b7a"), QColor("#8a5a2b")
STYLE = """
* { font-family: "PingFang TC"; font-size: 14pt; color: #23313f; }
QMainWindow, QWidget#page { background: #f6f7f4; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; padding: 10px 22px; margin-right: 4px; color: #5b6b7a;
               border-bottom: 3px solid transparent; }
QTabBar::tab:selected { color: #1f4e79; border-bottom: 3px solid #1f4e79; font-weight: 600; }
QPushButton { background: white; border: 1px solid #b9c3cc; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { border-color: #1f4e79; }
QPushButton:focus { border: 2px solid #1f4e79; }
QPushButton#primary { background: #1f4e79; color: white; border: none; font-weight: 600; padding: 10px; }
QPushButton#primary:hover { background: #2a6299; }
QListWidget, QTableWidget { background: white; border: 1px solid #dde2d8; border-radius: 8px; }
QListWidget::item { border-bottom: 1px solid #eef0eb; }
QListWidget::item:selected { background: #e3edf6; border-left: 4px solid #1f4e79; }
QHeaderView::section { background: #f0f2ee; border: none; border-bottom: 1px solid #dde2d8; padding: 6px; font-weight: 600; }
QLabel#count { color: #5b6b7a; }
QLabel#info { background: white; border: 1px solid #dde2d8; border-radius: 8px; padding: 10px 12px; }
"""


def _short(g, n):
    """地圖和表格上用的短名稱：大樓用代碼（例如 ED），餐廳這類地點用名字。"""
    return g.info(n)[0] if g.info(n)[4] == "building" else n


class MapView(QWidget):
    """校園地圖。有 shapes 時畫 OpenStreetMap 的大樓輪廓和道路，沒有就只畫點和線。

    綠色大樓表示有空教室，上面的數字是間數；橘線是路線，藍點是你的位置。可以用滾輪縮放、拖曳移動，點一下大樓會呼叫 on_pick(node_id)。
    """

    def __init__(self, campus, on_pick=None, legend="", shapes=None):
        """建立地圖，算出地圖要顯示的範圍。"""
        super().__init__()
        self.campus = campus
        self.on_pick = on_pick
        self.legend = legend
        self.shapes = shapes
        g = campus.graph
        self._blds = g.nodes(kind="building") or [n for n in g.nodes() if g.info(n)[4] != "room"]
        spots = self._blds + g.nodes(kind="poi")
        xs = [g.info(n)[2] for n in spots]
        ys = [g.info(n)[3] for n in spots]
        pad = 60 if shapes else 0
        self._box = (_lo(xs) - pad, _lo(ys) - pad, _hi(xs) + pad, _hi(ys) + pad)
        self._outline = {b["code"]: b["pts"] for b in shapes["buildings"]} if shapes else {}
        self._pois = g.nodes(kind="poi")
        self.free_count, self.route, self.here, self.goal = {}, [], None, None
        self.zoom, self.pan, self._drag = 1.0, QPointF(0, 0), None
        self.setMinimumSize(560, 420)
        self.setMouseTracking(False)

    def show_result(self, free_count, route, here=None, goal=None):
        """更新地圖要顯示的內容：每棟大樓有幾間空教室、路線、出發點和目的地。"""
        self.free_count, self.route, self.here, self.goal = dict(free_count), list(route), here, goal
        self.update()

    def _scale(self):
        x0, y0, x1, y1 = self._box
        m = 24
        w, h = _hi([self.width() - 2 * m, 1]), _hi([self.height() - 2 * m, 1])
        return _lo([w / _hi([x1 - x0, 1]), h / _hi([y1 - y0, 1])]) * self.zoom

    def _to_screen(self, x, y):
        x0, y0, x1, y1 = self._box
        s = self._scale()
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return QPointF(self.width() / 2 + (x - cx) * s + self.pan.x(),
                       self.height() / 2 - (y - cy) * s + self.pan.y())

    def _pt(self, n):
        return self._to_screen(*self.campus.graph.info(n)[2:4])

    def _poly(self, pts):
        return QPolygonF([self._to_screen(x, y) for x, y in pts])

    def wheelEvent(self, e):
        """用滾輪縮放，以滑鼠位置為中心。"""
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        new = _lo([_hi([self.zoom * f, 0.6]), 6.0])
        f = new / self.zoom
        c = QPointF(self.width() / 2, self.height() / 2)
        m = e.position()
        self.pan = (self.pan + c - m) * f + m - c
        self.zoom = new
        self.update()

    def mousePressEvent(self, e):
        """記下按下的位置。放開時如果沒有拖曳，才算點了一下。"""
        self._drag = (e.position(), QPointF(self.pan), False)

    def mouseMoveEvent(self, e):
        """拖曳來移動地圖。"""
        if self._drag:
            start, pan0, _ = self._drag
            d = e.position() - start
            if abs(d.x()) + abs(d.y()) > 4:
                self._drag = (start, pan0, True)
                self.pan = pan0 + d
                self.update()

    def mouseReleaseEvent(self, e):
        """放開滑鼠時，如果沒有拖曳就當作點選：選點到的大樓，或 30 像素內最近的大樓。"""
        moved = self._drag[2] if self._drag else False
        self._drag = None
        if moved or not self.on_pick:
            return
        pos = e.position()
        for n in self._blds:
            pts = self._outline.get(self.campus.graph.info(n)[0])
            if pts and self._poly(pts).containsPoint(pos, Qt.FillRule.OddEvenFill):
                return self.on_pick(n)
        best, best_d = None, 30 ** 2
        for n in self._blds + self._pois:
            p = self._pt(n)
            d = (p.x() - pos.x()) ** 2 + (p.y() - pos.y()) ** 2
            if d < best_d:
                best, best_d = n, d
        if best is not None:
            self.on_pick(best)

    def _route_points(self):
        """把路線換成螢幕上的折線。有道路形狀就沿著路畫，沒有就直接把點連起來。"""
        edges = self.shapes["edges"] if self.shapes else {}
        pts = []
        for a, b in zip(self.route, self.route[1:]):
            seg = edges.get(f"{a}|{b}")
            if seg is None and f"{b}|{a}" in edges:
                seg = edges[f"{b}|{a}"][::-1]
            if seg is None:
                seg = [self.campus.graph.info(a)[2:4], self.campus.graph.info(b)[2:4]]
            for x, y in seg:
                q = self._to_screen(x, y)
                if not pts or pts[-1] != q:
                    pts.append(q)
        return pts

    def paintEvent(self, _event):
        """畫出地圖、空教室標記、路線和地點名稱。"""
        g = self.campus.graph
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), C_GROUND)
        s = self._scale()
        if self.shapes:
            p.setPen(QPen(C_OTHER_EDGE, 1))
            p.setBrush(QBrush(C_OTHER))
            for pts in self.shapes["others"]:
                p.drawPolygon(self._poly(pts))
            for casing in (True, False):
                for r in self.shapes["roads"]:
                    if r["kind"] == "corridor":
                        continue
                    wide = r["kind"] in ("tertiary", "secondary", "service", "unclassified", "residential")
                    w = _hi([(7 if wide else 3.5) * s, 2 if wide else 1.2])
                    if casing:
                        pen = QPen(C_ROAD_EDGE, w + 2)
                    else:
                        pen = QPen(C_ROAD, w)
                        if r["kind"] == "steps":
                            pen = QPen(C_STEPS, w, Qt.PenStyle.DashLine)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                    p.setPen(pen)
                    p.drawPolyline(QPolygonF([self._to_screen(x, y) for x, y in r["pts"]]))
        else:
            p.setPen(QPen(C_ROAD_EDGE, 3))
            spots = set(self._blds)
            for a, b, _ in g.edges():
                if a in spots and b in spots:
                    p.drawLine(self._pt(a), self._pt(b))
        for n in self._blds:  # 畫教學大樓
            code = g.info(n)[0]
            free = self.free_count.get(code, 0)
            pts = self._outline.get(code)
            if pts:
                p.setPen(QPen(C_FREE if free else C_TEACH_EDGE, 2))
                p.setBrush(QBrush(C_FREE_FILL if free else C_TEACH))
                p.drawPolygon(self._poly(pts))
        route = self._route_points()
        if len(route) > 1:
            for color, w in ((QColor("white"), 10), (C_ROUTE, 6)):
                pen = QPen(color, w)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen)
                p.drawPolyline(QPolygonF(route))
        font = QFont(FONT_FAMILY)
        for n in self._pois:  # 餐廳和自習區畫成小方塊；被選進多站行程的，改成綠色並標上第幾站
            c = self._pt(n)
            p.setPen(QPen(QColor("white"), 2))
            p.setBrush(QBrush(C_POI))
            p.drawRoundedRect(QRectF(c.x() - 6, c.y() - 6, 12, 12), 3, 3)
            num = self.free_count.get(n, 0)
            if num:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(C_FREE))
                p.drawEllipse(c, 11, 11)
                font.setPointSize(10)
                font.setWeight(QFont.Weight.Bold)
                p.setFont(font)
                p.setPen(QColor("white"))
                p.drawText(QRectF(c.x() - 11, c.y() - 11, 22, 22), Qt.AlignmentFlag.AlignCenter, str(num))
        for n in self._blds:
            code = g.info(n)[0]
            free = self.free_count.get(code, 0)
            c = self._pt(n)
            if not self.shapes:
                p.setPen(QPen(QColor("white"), 2))
                p.setBrush(QBrush(C_FREE if free else C_TEACH_EDGE))
                p.drawEllipse(c, 11, 11)
            if free:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(C_FREE))
                p.drawEllipse(c, 11, 11)
                font.setPointSize(10)
                font.setWeight(QFont.Weight.Bold)
                p.setFont(font)
                p.setPen(QColor("white"))
                p.drawText(QRectF(c.x() - 11, c.y() - 11, 22, 22), Qt.AlignmentFlag.AlignCenter, str(free))
        if self.goal is not None:
            p.setPen(QPen(C_ROUTE, 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(self._pt(self.goal), 17, 17)
        if self.here is not None:
            c = self._pt(self.here)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(31, 78, 121, 45)))
            p.drawEllipse(c, 24, 24)
            p.setPen(QPen(QColor("white"), 3))
            p.setBrush(QBrush(C_ACCENT))
            p.drawEllipse(c, 9, 9)
        labels = [(self._pt(n), g.info(n)[0], 13, QFont.Weight.DemiBold, C_INK) for n in self._blds]
        labels += [(self._pt(n), n, 11, QFont.Weight.Normal, C_POI) for n in self._pois]
        taken = [QRectF(c.x() - 12, c.y() - 12, 24, 24) for c, *_ in labels]  # 圓點佔掉的範圍
        for c, text, size, weight, color in labels:  # 文字最後畫，加白邊比較好讀；放右邊會撞到別的字，就改試左、上、下
            font.setPointSize(size)
            font.setWeight(weight)
            path = QPainterPath()
            path.addText(QPointF(0, 0), font, text)
            box = path.boundingRect()
            w, h = box.width(), box.height()
            tries = [QPointF(c.x() + 14, c.y() - h / 2), QPointF(c.x() - 14 - w, c.y() - h / 2),
                     QPointF(c.x() - w / 2, c.y() - 14 - h), QPointF(c.x() - w / 2, c.y() + 14)]
            own = QRectF(c.x() - 12, c.y() - 12, 24, 24)
            spot, fewest = tries[0], len(taken) + 1
            for q in tries:  # 挑撞到最少的位置，完全不撞就直接用
                r = QRectF(q.x(), q.y(), w, h)
                hits = sum(1 for o in taken if o != own and r.intersects(o))
                if hits < fewest:
                    spot, fewest = q, hits
                if hits == 0:
                    break
            taken.append(QRectF(spot.x(), spot.y(), w, h))
            path.translate(spot.x() - box.x(), spot.y() - box.y())
            p.setPen(QPen(QColor(255, 255, 255, 230), 3.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(color))
            p.drawPath(path)
        font.setPointSize(12)
        font.setWeight(QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(C_MUTED)
        lines = [self.legend, "滾輪縮放、拖曳移動"] if self.legend else []
        if self.shapes:
            lines.append("地圖資料 © OpenStreetMap contributors")
        if lines:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(255, 255, 255, 215)))
            width = _hi([p.fontMetrics().horizontalAdvance(s) for s in lines])
            p.drawRoundedRect(QRectF(4, self.height() - 14 - 20 * len(lines), width + 16, 20 * len(lines) + 10), 6, 6)
            p.setPen(C_MUTED)
        for i, line in enumerate(reversed(lines)):
            p.drawText(QPointF(12, self.height() - 12 - i * 20), line)
        p.end()


def _lo(v):  # 不用內建的 min，自己找最小的
    best = v[0]
    for x in v:
        if x < best:
            best = x
    return best


def _hi(v):
    best = v[0]
    for x in v:
        if x > best:
            best = x
    return best


def _until_text(u):
    return "今天之後都沒課" if u >= len(PERIODS) else f"可用到 {PERIOD_TIMES[u][0]}"


def _walk_text(sec):
    if sec == math.inf:
        return "走不到"
    m, s = divmod(int(round(sec)), 60)
    return f"步行 {m} 分 {s:02d} 秒（約 {round(sec * WALK_SPEED / 10) * 10} 公尺）"


class QueryTab(QWidget):
    """空教室查詢分頁：列出符合條件的空教室，附上距離和可以用到幾點，可以切換排序；點一間就畫出路線。"""

    def __init__(self, nav, shapes=None):
        """建立查詢條件、結果清單和地圖。"""
        super().__init__()
        self.nav = nav
        self.origin = QComboBox()
        for node, label in nav.places():
            self.origin.addItem(label, node)
        self.day = QComboBox()
        self.day.addItems([f"星期{d}" for d in DAYS])
        self.start = QComboBox()
        self.start.addItems([f"第 {c} 節（{PERIOD_TIMES[i][0]}）" for i, c in enumerate(PERIODS)])
        self.start.setCurrentIndex(PERIODS.index("1"))
        now_btn = QPushButton("現在")
        now_btn.clicked.connect(self.set_now)
        self.length = QSpinBox()
        self.length.setRange(1, len(PERIODS))
        self.length.setSuffix(" 節")
        self.people = QSpinBox()
        self.people.setRange(1, 500)
        self.people.setValue(30)
        self.people.setSuffix(" 人")
        self.building = QComboBox()
        self.building.addItem("全部", None)
        for code, b in nav.campus.buildings.items():
            self.building.addItem(f"{code} {b.label}" if b.label != code else code, code)
        self.order = QComboBox()
        self.order.addItem("由近到遠", "near")
        self.order.addItem("可以用最久", "long")
        self.finder = QComboBox()
        self.finder.addItems(list(FINDERS))
        self.finder.setCurrentText("A*")
        go = QPushButton("查空教室")
        go.setObjectName("primary")
        go.clicked.connect(self.run_free)
        self.order.currentIndexChanged.connect(lambda _: self.rows and self.run_free())
        self.results = QListWidget()
        self.results.currentRowChanged.connect(self.show_route)
        self.info = QLabel("在地圖上點你所在的大樓，或選好條件按「查空教室」。")
        self.info.setObjectName("info")
        self.info.setWordWrap(True)
        self.rows = []

        when = QHBoxLayout()
        when.addWidget(self.start, 1)
        when.addWidget(now_btn)
        form = QFormLayout()
        for label, w in (("我在", self.origin), ("星期", self.day), ("從", when),
                         ("要用", self.length), ("人數", self.people), ("限定大樓", self.building),
                         ("排序", self.order), ("找路方法", self.finder)):
            form.addRow(label, w)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(go)
        self.results.setMinimumWidth(360)
        self.count = QLabel("結果")
        self.count.setObjectName("count")
        left.addWidget(self.count)
        left.addWidget(self.results, 1)
        self.map = MapView(nav.campus, self.pick, "點大樓或餐廳＝我在這　綠色＝有空教室（數字是間數）　棕色方塊＝餐廳、自習區", shapes)
        right = QVBoxLayout()
        right.addWidget(self.map, 1)
        right.addWidget(self.info)
        lay = QHBoxLayout(self)
        lay.addLayout(left, 0)
        lay.addLayout(right, 1)

    def pick(self, node):
        """在地圖上點了一棟大樓：把它設成出發點，再重新查詢。"""
        i = self.origin.findData(node)
        if i >= 0:
            self.origin.setCurrentIndex(i)
            self.run_free()

    def set_now(self):
        """把星期和節次設成現在的時間。"""
        cur = current_period(datetime.now())
        if cur is None:
            self.info.setText("今天的課都上完了，請手動選星期和節次。")
            return
        self.day.setCurrentIndex(cur[0] - 1)
        self.start.setCurrentIndex(cur[1])

    def run_free(self):
        """查空教室並列出結果，再畫出走到第一間的路線。"""
        args = (self.day.currentIndex() + 1, self.start.currentIndex(), self.length.value(), self.people.value())
        try:
            self.rows = self.nav.free_rooms(*args, origin=self.origin.currentData(),
                                            building=self.building.currentData(),
                                            order=self.order.currentData())
            near = self.nav.nearest(self.origin.currentData(), *args, finder=self.finder.currentText())
        except ValueError as e:
            return self._error(e)
        blds = self.nav.campus.buildings
        free_count = {}
        self.results.blockSignals(True)
        self.results.clear()
        for room, sec, until in self.rows:
            free_count[room.building] = free_count.get(room.building, 0) + 1
            b = blds[room.building]
            floor = f"B{-room.floor}" if room.floor < 0 else f"{room.floor}F"
            color = "#2f8f5b" if until >= len(PERIODS) else "#b5651d"
            row = QLabel(f"<span style='font-size:17pt;font-weight:600'>{room.room_id}</span>"
                         f"&nbsp;&nbsp;<span style='color:#5b6b7a'>{b.label} {floor}</span><br>"
                         f"{_walk_text(sec)}<br><span style='color:{color}'>{_until_text(until)}</span>"
                         f"<span style='color:#5b6b7a'>・{room.capacity} 人</span>")
            row.setContentsMargins(10, 6, 10, 8)
            row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            it = QListWidgetItem()
            self.results.addItem(it)
            self.results.setItemWidget(it, row)  # 要先放進清單、套上樣式，量到的高度才準
            row.ensurePolished()
            it.setSizeHint(QSize(10, row.sizeHint().height()))
        self.results.blockSignals(False)
        self.free_count = free_count
        self.count.setText(f"結果：{len(self.rows)} 間" + ("（點一間看路線）" if self.rows else ""))
        self.nearest_text = ""
        if near is not None:
            self.nearest_text = (f"找最近的空教室時，提早停止的 Dijkstra 只展開 "
                                 f"{near.expanded['Dijkstra(heap)']} 個點就找到，不用算完整張圖。")
        if self.rows:
            self.results.setCurrentRow(0)
        else:
            self.map.show_result({}, [], self.origin.currentData())
            self.info.setText("這段時間沒有符合條件的空教室。")

    def show_route(self, row):
        """畫出走到清單第 row 間的路線，並列出三種找路方法各展開幾個點。"""
        if not 0 <= row < len(self.rows):
            return
        room, _, until = self.rows[row]
        best, exp = self.nav.route(self.origin.currentData(), room.node_id, self.finder.currentText())
        self.map.show_result(self.free_count, best.path, self.origin.currentData(),
                             best.path[-2] if len(best.path) > 1 else room.node_id)
        exp_text = "／".join(f"{k} {v}" for k, v in exp.items())
        self.info.setText(f"{self.nav.label(self.origin.currentData())} → {room.room_id}："
                          f"{_walk_text(best.cost)}，{_until_text(until)}。{self.nearest_text}\n"
                          f"三種找路方法展開的點數：{exp_text}")

    def _error(self, e):
        QMessageBox.warning(self, "沒辦法查", str(e))


class TourTab(QWidget):
    """多站行程分頁：選起點、終點，勾 2-8 個地點，三種方法的結果並排比較。"""

    def __init__(self, nav, shapes=None):
        """建立起點、終點、地點清單、結果表格和地圖。"""
        super().__init__()
        self.nav = nav
        self.start, self.end = QComboBox(), QComboBox()
        self.stops = QListWidget()
        for node, label in nav.places():
            self.start.addItem(label, node)
            self.end.addItem(label, node)
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, node)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked)
            self.stops.addItem(it)
        btn = QPushButton("排出最短順序")
        btn.setObjectName("primary")
        btn.clicked.connect(self.run)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["方法", "走訪順序", "總秒數", "計算 ms", "保證最短"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellClicked.connect(lambda row, _: self._show(row))
        self.plans = []
        self.map = MapView(nav.campus, self.pick, "點大樓或餐廳＝勾選或取消　綠色數字＝第幾站　藍點＝出發　橘圈＝終點", shapes)
        left = QVBoxLayout()
        form = QFormLayout()
        form.addRow("出發", self.start)
        form.addRow("最後到", self.end)
        left.addLayout(form)
        left.addWidget(QLabel("中間要去（勾 2-8 個，或在地圖上點）"))
        left.addWidget(self.stops)
        left.addWidget(btn)
        right = QVBoxLayout()
        right.addWidget(self.table)
        right.addWidget(self.map, 1)
        lay = QHBoxLayout(self)
        lay.addLayout(left, 0)
        lay.addLayout(right, 1)

    def pick(self, node):
        """在地圖上點一棟大樓：勾選它，已經勾了就取消。"""
        for i in range(self.stops.count()):
            it = self.stops.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == node:
                on = it.checkState() == Qt.CheckState.Checked
                it.setCheckState(Qt.CheckState.Unchecked if on else Qt.CheckState.Checked)

    def run(self):
        """排多站行程：三種方法的結果放進表格，地圖畫出最短的那個。"""
        stops = [self.stops.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.stops.count())
                 if self.stops.item(i).checkState() == Qt.CheckState.Checked]
        try:
            self.plans = self.nav.plan_tour(self.start.currentData(), self.end.currentData(), stops)
        except ValueError as e:
            QMessageBox.warning(self, "沒辦法排", str(e))
            return
        self.table.setRowCount(len(self.plans))
        for row, p in enumerate(self.plans):
            best = "是" if p.optimal else ("超時，非最佳" if p.timed_out else "否")
            for col, text in enumerate((p.name, " → ".join(_short(self.nav.campus.graph, n) for n in p.order),
                                        f"{p.cost:.0f}", f"{p.ms:.2f}", best)):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.table.resizeColumnsToContents()
        self._show(len(self.plans) - 1)

    def _show(self, row):
        if 0 <= row < len(self.plans):
            p = self.plans[row]
            route = []
            for leg in p.legs:
                route += leg if not route else leg[1:]
            marks = {_short(self.nav.campus.graph, n): i + 1 for i, n in enumerate(p.order)}
            self.map.show_result(marks, route, self.start.currentData(), self.end.currentData())


class BenchTab(QWidget):
    """效能比較分頁：顯示 benchmark.py 產生的圖和表。還沒跑過的話顯示提示。"""

    def __init__(self, results_dir=RESULTS):
        """讀出效能比較的圖和表，顯示在分頁上。"""
        super().__init__()
        inner = QWidget()
        lay = QVBoxLayout(inner)
        found = False
        for name, title in (("slots", "時段查詢：binary search vs 線性掃描"),
                            ("paths", "找路：Dijkstra(heap) vs Dijkstra(list) vs A*"),
                            ("tsp", "多站順序：暴力 vs 貪婪 vs Held-Karp")):
            png, csv_path = results_dir / f"{name}.png", results_dir / f"{name}.csv"
            if not csv_path.exists():
                continue
            found = True
            lay.addWidget(QLabel(f"<b>{title}</b>"))
            if png.exists():
                pic = QLabel()
                pic.setPixmap(QPixmap(str(png)).scaledToWidth(760, Qt.TransformationMode.SmoothTransformation))
                lay.addWidget(pic)
            with open(csv_path, encoding="utf-8") as f:
                rows = list(csv.reader(f))
            t = QTableWidget(len(rows) - 1, len(rows[0]))
            t.setHorizontalHeaderLabels(rows[0])
            for i, r in enumerate(rows[1:]):
                for j, v in enumerate(r):
                    t.setItem(i, j, QTableWidgetItem(v))
            t.setMinimumHeight(60 + 34 * (len(rows) - 1))
            lay.addWidget(t)
        if not found:
            lay.addWidget(QLabel("還沒有效能比較結果，請先在終端機跑：python benchmark.py"))
        lay.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        QVBoxLayout(self).addWidget(scroll)


class MainWindow(QMainWindow):
    """主視窗，放三個分頁。"""

    def __init__(self, nav, shapes=None):
        """建立主視窗。shapes 是畫地圖用的大樓輪廓和道路，沒有就只畫點和線。"""
        super().__init__()
        self.setWindowTitle("交大空教室導航（光復校區）")
        self.resize(1280, 720)
        f = QFont(FONT_FAMILY)
        f.setPointSize(FONT_PT)
        self.setFont(f)
        app = QApplication.instance()
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # 電腦開深色模式時輸入框會變黑，所以固定用淺色
        app.setStyle("Fusion")  # 讓 Mac 和 Windows 上看起來一樣
        app.setPalette(app.style().standardPalette())
        self.setStyleSheet(STYLE)
        self.query, self.tour, self.bench = QueryTab(nav, shapes), TourTab(nav, shapes), BenchTab()
        tabs = QTabWidget()
        tabs.addTab(self.query, "空教室查詢")
        tabs.addTab(self.tour, "多站行程")
        tabs.addTab(self.bench, "效能比較")
        self.tabs = tabs
        self.setCentralWidget(tabs)
