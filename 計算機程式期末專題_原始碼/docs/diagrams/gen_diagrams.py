"""畫報告用的程式設計圖（分層圖、UML、流程圖、資料管線圖），輸出 16:9 的 HTML 和 PNG。"""
import sys
import unicodedata
from pathlib import Path
from html import escape

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

# 配色：白底、深灰字、紅色強調
PAPER, PAPER2, INK, MUTED, SOFT = "#FFFFFF", "#F3F1EF", "#1C1A1D", "#5F5A62", "#6B6570"
RULE, RULE_SOLID, ACCENT, ACCENT_TINT, LINK = "rgba(28,26,29,0.12)", "#C9C4C8", "#B8341F", "#FDF1EE", "#2e5aa8"
SANS = "'Helvetica Neue', Arial, 'PingFang TC', 'Noto Sans TC', 'Microsoft JhengHei', sans-serif"
MONO = "Menlo, ui-monospace, 'PingFang TC', 'Noto Sans Mono CJK TC', monospace"
SERIF = "Georgia, 'Noto Serif TC', 'PingFang TC', serif"
W, H = 1280, 720
NAME, SUB, LBL = 16, 12, 12  # 字級：名稱、副標、箭頭標籤

KINDS = {  # 每種方框的填色、框線顏色、虛線樣式
    "focal": (ACCENT_TINT, ACCENT, None),
    "backend": ("#ffffff", INK, None),
    "store": ("rgba(28,26,29,0.05)", MUTED, None),
    "external": ("rgba(28,26,29,0.03)", "rgba(28,26,29,0.30)", None),
    "input": ("rgba(95,90,98,0.10)", SOFT, None),
}


def cjk(s):
    return any(unicodedata.east_asian_width(c) in "WF" for c in s)


def tw(s, size, mono=False):
    """估計一段字有多寬：中文字算 1 個字寬，其他字元算 0.6 個字寬（等寬字型 0.62）。"""
    return sum(size if unicodedata.east_asian_width(c) in "WF" else size * (0.62 if mono else 0.60) for c in s)


class Diagram:
    def __init__(self, slug):
        self.slug = slug
        self.zones, self.arrows, self.nodes, self.labels, self.extra = [], [], [], [], []
        self.rects = {}  # 每個方框的位置和大小
        self.masks = []  # 箭頭標籤底下的遮罩範圍
        self.segs = []   # 每條線段和它連接的兩個方框

    # ---------- 基本圖形 ----------
    def text(self, x, y, s, size, fill=INK, weight=400, mono=False, anchor="middle", italic=False, family=None):
        fam = family or (MONO if mono else SANS)
        st = ' font-style="italic"' if italic else ""
        return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}"{st} '
                f'font-family="{fam}" text-anchor="{anchor}">{escape(s)}</text>')

    def _reg(self, nid, x, y, w, h):
        for v in (x, y, w, h):
            assert v % 4 == 0, f"{self.slug}:{nid} off 4px grid: {(x, y, w, h)}"
        self.rects[nid] = (x, y, w, h)

    def _fit(self, nid, s, size, mono, avail):
        need = tw(s, size, mono)
        assert need <= avail, f"{self.slug}:{nid} text too wide ({need:.0f}>{avail}): {s}"

    def zone(self, x, y, w, h, label, kind="plain"):
        if kind == "security":
            fill, stroke, dash, lc = "none", "rgba(184,52,31,0.50)", ' stroke-dasharray="4,4"', ACCENT
        else:
            fill, stroke, dash, lc = "rgba(28,26,29,0.02)", RULE_SOLID, "", MUTED
        self.zones.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1"{dash}/>')
        self.zones.append(self.text(x + 16, y + 26, label, 14, lc, 600, anchor="start"))
        self._fit("zone", label, 14, False, w - 32)

    def node(self, nid, x, y, w, h, kind, name, subs=(), shape="rect"):
        self._reg(nid, x, y, w, h)
        fill, stroke, dash = KINDS[kind]
        out = []
        cx = x + w // 2
        if shape == "diamond":
            cy = y + h // 2
            pts = f"{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}"
            out.append(f'<polygon points="{pts}" fill="{PAPER}"/>')
            out.append(f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
            out.append(self.text(cx, cy + 6, name, NAME, INK, 600))
            self._fit(nid, name, NAME, False, w // 2)
            self.nodes.append("\n".join(out))
            return
        rx = 20 if shape == "oval" else 6
        sw = 1.2 if kind == "focal" else 1
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{PAPER}"/>')
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        n = len(subs)
        block = 20 + (6 + 18 * n if n else 0)
        top = y + (h - block) / 2
        assert top >= y + 8, f"{self.slug}:{nid} box too short"
        out.append(self.text(cx, round(top + 15), name, NAME, INK, 600))
        self._fit(nid, name, NAME, False, w - 24)
        for i, s in enumerate(subs):
            by = round(top + 20 + 6 + 13 + 18 * i)
            if cjk(s):
                out.append(self.text(cx, by, s, SUB, MUTED, 500))
                self._fit(nid, s, SUB, False, w - 24)
            else:
                out.append(self.text(cx, by, s, SUB, MUTED, mono=True))
                self._fit(nid, s, SUB, True, w - 24)
        self.nodes.append("\n".join(out))

    def uml(self, nid, x, y, w, file, name, attrs=(), ops=(), abstract=False, focal=False):
        """畫一個 UML 類別方框：上面是檔名和類別名稱，下面分成屬性和方法兩格。"""
        band = 52
        comps = [c for c in (attrs, ops) if c]
        h = band + sum(len(c) * 18 + 16 for c in comps)
        h = -(-h // 4) * 4
        self._reg(nid, x, y, w, h)
        fill, stroke = (ACCENT_TINT, ACCENT) if focal else ("#ffffff", INK)
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{PAPER}"/>',
               f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{1.2 if focal else 1}"/>']
        cx = x + w // 2
        out.append(self.text(cx, y + 18, file, 10, SOFT, mono=True))
        out.append(self.text(cx, y + 40, name, NAME, INK, 600, italic=abstract))
        self._fit(nid, name, NAME, False, w - 24)
        self._fit(nid, file, 10, True, w - 24)
        cy = y + band
        for comp in comps:
            out.append(f'<line x1="{x}" y1="{cy}" x2="{x + w}" y2="{cy}" stroke="{stroke}" stroke-opacity="0.35" stroke-width="1"/>')
            for i, s in enumerate(comp):
                italic = abstract and comp is ops
                out.append(self.text(x + 12, cy + 21 + 18 * i, s, SUB, INK if not s.startswith("…") else SOFT,
                                     mono=True, anchor="start", italic=italic))
                self._fit(nid, s, SUB, True, w - 24)
            cy += len(comp) * 18 + 16
        self.nodes.append("\n".join(out))
        return h

    def arrow(self, pts, src, dst, color=MUTED, dash=None, end="arrow", start=None, width=1.2):
        r = 8
        d = f"M{pts[0][0]},{pts[0][1]}"
        for i in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
            assert x0 == x1 or y0 == y1, f"{self.slug}: diagonal {pts}"
            def toward(ax, ay, bx, by, dist):
                if ax == bx:
                    return ax, ay + (dist if by > ay else -dist)
                return ax + (dist if bx > ax else -dist), ay
            p = toward(x1, y1, x0, y0, r)
            q = toward(x1, y1, x2, y2, r)
            d += f" L{p[0]},{p[1]} Q{x1},{y1} {q[0]},{q[1]}"
        assert pts[-2][0] == pts[-1][0] or pts[-2][1] == pts[-1][1], f"{self.slug}: diagonal end {pts}"
        d += f" L{pts[-1][0]},{pts[-1][1]}"
        attrs = f'fill="none" stroke="{color}" stroke-width="{width}"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        if end:
            attrs += f' marker-end="url(#{self.slug}-{end})"'
        if start:
            attrs += f' marker-start="url(#{self.slug}-{start})"'
        self.arrows.append(f'<path d="{d}" {attrs}/>')
        for a, b in zip(pts, pts[1:]):
            self.segs.append(((a, b), src, dst))

    def label(self, cx, cy, s, color=SOFT):
        """在 (cx, cy) 放箭頭標籤，底下墊一塊不透明的遮罩避免和線重疊。"""
        mono = not cjk(s)
        w = -(-(tw(s, LBL, mono) + 8) // 4) * 4
        h = 16
        x, y = cx - w / 2, cy - h / 2
        self.masks.append((x, y, w, h, s))
        self.labels.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{PAPER}"/>\n'
                           + self.text(cx, cy + 4, s, LBL, color, 500 if not mono else 400, mono=mono))

    def callout(self, x, y, lines, size=14):
        for i, s in enumerate(lines):
            self.extra.append(self.text(x, y + i * 22, s, size, MUTED, anchor="start", family=SERIF))
            self.masks.append((x, y + i * 22 - size, tw(s, size), size + 4, s))
            assert x + tw(s, size) <= W - 40, f"{self.slug} callout too wide: {s}"

    # ---------- 檢查方框和線有沒有重疊 ----------
    def check(self):
        def inter(a, b, pad=0):
            ax, ay, aw, ah = a
            bx, by, bw, bh = b
            return ax < bx + bw - pad and bx + pad < ax + aw and ay < by + bh - pad and by + pad < ay + ah
        for m in self.masks:
            for nid, r in self.rects.items():
                assert not inter(m[:4], r), f"{self.slug}: label '{m[4]}' overlaps node {nid}"
        for ((x1, y1), (x2, y2)), src, dst in self.segs:
            sr = (min(x1, x2), min(y1, y2), abs(x2 - x1) or 0.1, abs(y2 - y1) or 0.1)
            for nid, r in self.rects.items():
                if nid in (src, dst):
                    continue
                assert not inter(sr, r, 1), f"{self.slug}: segment {(x1, y1, x2, y2)} crosses node {nid}"
            for m in self.masks:
                assert not inter(sr, (m[0] - 5, m[1] - 5, m[2] + 10, m[3] + 10)), \
                    f"{self.slug}: label '{m[4]}' within 6px of a connector"
        for nid, (x, y, w, h) in self.rects.items():
            assert 40 <= x and x + w <= W - 40 and 40 <= y and y + h <= H - 80, f"{self.slug}: {nid} outside safe area"

    # ---------- 圖例和輸出頁面 ----------
    def legend(self, items):
        y = 652
        out = [f'<line x1="40" y1="{y}" x2="{W - 40}" y2="{y}" stroke="rgba(28,26,29,0.10)" stroke-width="0.8"/>',
               self.text(40, y + 34, "圖例", 12, MUTED, 600, anchor="start")]
        x = 96
        for kind, spec, text in items:
            cy = y + 30
            if kind == "box":
                fill, stroke, dash = spec
                da = f' stroke-dasharray="{dash}"' if dash else ""
                out.append(f'<rect x="{x}" y="{cy - 9}" width="28" height="18" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1"{da}/>')
                x += 36
            elif kind == "oval":
                out.append(f'<rect x="{x}" y="{cy - 9}" width="28" height="18" rx="9" fill="#ffffff" stroke="{INK}" stroke-width="1"/>')
                x += 36
            elif kind == "diamond":
                out.append(f'<polygon points="{x + 14},{cy - 10} {x + 28},{cy} {x + 14},{cy + 10} {x},{cy}" fill="#ffffff" stroke="{INK}" stroke-width="1"/>')
                x += 36
            elif kind == "arrow":
                color, dash, end, start = spec
                da = f' stroke-dasharray="{dash}"' if dash else ""
                me = f' marker-end="url(#{self.slug}-{end})"' if end else ""
                ms = f' marker-start="url(#{self.slug}-{start})"' if start else ""
                out.append(f'<line x1="{x}" y1="{cy}" x2="{x + 40}" y2="{cy}" stroke="{color}" stroke-width="1.2"{da}{me}{ms}/>')
                x += 48
            out.append(self.text(x, cy + 4, text, 12, MUTED, 500, anchor="start"))
            x += tw(text, 12) + 28
        assert x <= W - 20, f"{self.slug}: legend too wide ({x})"
        self.legend_svg = "\n".join(out)

    def write(self, eyebrow, title, desc, fname):
        self.check()
        s = self.slug
        defs = f"""
<marker id="{s}-arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto" markerUnits="userSpaceOnUse"><polygon points="0 0, 10 4, 0 8" fill="{MUTED}"/></marker>
<marker id="{s}-arrow-accent" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto" markerUnits="userSpaceOnUse"><polygon points="0 0, 10 4, 0 8" fill="{ACCENT}"/></marker>
<marker id="{s}-arrow-link" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto" markerUnits="userSpaceOnUse"><polygon points="0 0, 10 4, 0 8" fill="{LINK}"/></marker>
<marker id="{s}-tri" markerWidth="20" markerHeight="16" refX="19" refY="8" orient="auto" markerUnits="userSpaceOnUse"><polygon points="1 1, 19 8, 1 15" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/></marker>
<marker id="{s}-tri-accent" markerWidth="20" markerHeight="16" refX="19" refY="8" orient="auto" markerUnits="userSpaceOnUse"><polygon points="1 1, 19 8, 1 15" fill="{PAPER}" stroke="{ACCENT}" stroke-width="1.2"/></marker>
<marker id="{s}-dia" markerWidth="22" markerHeight="12" refX="1" refY="6" orient="auto" markerUnits="userSpaceOnUse"><polygon points="1 6, 11 1, 21 6, 11 11" fill="{INK}"/></marker>
<marker id="{s}-dia-open" markerWidth="22" markerHeight="12" refX="1" refY="6" orient="auto" markerUnits="userSpaceOnUse"><polygon points="1 6, 11 1, 21 6, 11 11" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/></marker>
<marker id="{s}-open" markerWidth="12" markerHeight="10" refX="11" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M1,1 L11,5 L1,9" fill="none" stroke="{INK}" stroke-width="1.2"/></marker>"""
        body = "\n".join(self.zones + self.arrows + self.nodes + self.labels + self.extra + [self.legend_svg])
        html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: {SANS}; background: {PAPER}; color: {INK}; min-height: 100vh;
           display: flex; align-items: center; justify-content: center; padding: 3rem 2rem; }}
    .frame {{ max-width: 1320px; width: 100%; min-width: 0; }}
    .diagram-container {{ width: 100%; overflow-x: auto; }}
    .eyebrow {{ font-family: {MONO}; font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em;
               text-transform: uppercase; color: {MUTED}; margin-bottom: 0.5rem; }}
    h1 {{ font-family: {SERIF}; font-size: clamp(1.5rem, 2.4vw + 0.75rem, 2rem); font-weight: 400;
         letter-spacing: -0.01em; line-height: 1.15; margin-bottom: 1.5rem; }}
    svg {{ width: 100%; min-width: {W}px; display: block; }}
    @media print {{ .diagram-container {{ overflow-x: visible; }} svg {{ min-width: 0; }} }}
  </style>
</head>
<body>
  <div class="frame">
    <p class="eyebrow">{escape(eyebrow)}</p>
    <h1>{escape(title)}</h1>
    <div class="diagram-container">
      <svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{s}-title {s}-desc">
        <title id="{s}-title">{escape(title)}</title>
        <desc id="{s}-desc">{escape(desc)}</desc>
        <defs>{defs}
        </defs>
        <rect width="100%" height="100%" fill="{PAPER}"/>
{body}
      </svg>
    </div>
  </div>
</body>
</html>
"""
        (OUT / fname).write_text(html, encoding="utf-8")
        print("wrote", fname)


LEG_FOCAL = ("box", (ACCENT_TINT, ACCENT, None))
LEG_BACK = ("box", ("#ffffff", INK, None))
LEG_STORE = ("box", ("rgba(28,26,29,0.05)", MUTED, None))
LEG_EXT = ("box", ("rgba(28,26,29,0.03)", "rgba(28,26,29,0.30)", None))
LEG_ZONE = ("box", ("rgba(28,26,29,0.02)", RULE_SOLID, None))
LEG_SEC = ("box", ("none", "rgba(184,52,31,0.50)", "4,4"))
UML_LEGEND = [
    ("arrow", (INK, None, "tri", None), "繼承"),
    ("arrow", (INK, "5,4", "tri", None), "實作"),
    ("arrow", (INK, None, None, "dia"), "組合（擁有）"),
    ("arrow", (INK, None, None, "dia-open"), "聚合（持有）"),
    ("arrow", (INK, None, "open", None), "關聯"),
    ("arrow", (INK, "4,3", "open", None), "相依（使用）"),
]

# ======================= 01 系統分層圖 =======================
d = Diagram("layers")
d.zone(320, 268, 864, 172, "核心：資料模型與演算法（不 import PyQt6）")
d.arrow([(752, 112), (752, 152)], "ui", "nav", ACCENT, end="arrow-accent")
d.label(792, 132, "呼叫功能", ACCENT)
d.arrow([(752, 224), (752, 268)], "nav", None)
d.label(776, 246, "呼叫")
d.arrow([(520, 76), (140, 76), (140, 312)], "ui", "loader")
d.label(330, 60, "load_campus()")
d.arrow([(140, 416), (140, 496)], "loader", "data")
d.label(164, 456, "讀檔")
d.arrow([(240, 364), (320, 364)], "loader", None)
d.label(280, 348, "建立物件")
d.arrow([(988, 364), (932, 364)], "tour", "path")
d.arrow([(428, 416), (428, 496)], "models", "base")
d.label(484, 468, "排序、二分搜尋")
d.arrow([(644, 416), (644, 496)], "graph", "base")
d.label(676, 468, "Queue")
d.arrow([(860, 416), (860, 496)], "path", "base")
d.label(928, 468, "MinHeap · Stack")
d.arrow([(984, 188), (1212, 188), (1212, 540), (1164, 540)], "nav", "base")
d.label(1098, 172, "merge_sort")
d.node("ui", 520, 40, 464, 72, "backend", "介面：main.py · gui.py", ["MainWindow · QueryTab · TourTab · MapView"])
d.node("nav", 520, 152, 464, 72, "focal", "service.py · Navigator", ["free_rooms · route · nearest · plan_tour"])
d.node("models", 340, 312, 176, 104, "backend", "models.py", ["Building · Room", "Timetable"])
d.node("graph", 556, 312, 176, 104, "backend", "graph.py", ["CampusGraph", "heuristic()"])
d.node("path", 772, 312, 160, 104, "backend", "pathfinding.py", ["PathFinder ×3", "dijkstra_all"])
d.node("tour", 988, 312, 176, 104, "backend", "tour.py", ["RouteOrderer ×3", "distance_matrix"])
d.node("base", 340, 496, 824, 88, "backend", "手寫基礎：structures.py · sorting.py",
       ["Stack · Queue · MinHeap · merge_sort · lower_bound"])
d.node("loader", 40, 312, 200, 104, "backend", "loader.py", ["load_campus()", "→ Campus"])
d.node("data", 40, 496, 200, 112, "store", "data/", ["nodes · edges", "rooms · occupancy", "map_shapes.json"])
d.legend([(*LEG_FOCAL, "功能入口（GUI 用它做 F1–F3）"), (*LEG_BACK, "程式檔（.py）"), (*LEG_STORE, "資料檔"),
          (*LEG_ZONE, "核心區"), ("arrow", (MUTED, None, "arrow", None), "呼叫／讀取（箭頭指向被使用的一方）")])
d.write("Architecture · 交大空教室導航", "系統分層總覽：誰呼叫誰",
        "main.py 用 loader 讀 data/ 建出 Campus，gui 透過 service.Navigator 使用三個功能，Navigator 再呼叫 models、graph、pathfinding、tour，最底層是手寫的 structures 與 sorting。",
        "01_layers.html")

# ======================= 02 資料模型 UML =======================
d = Diagram("uml-model")
# 先畫關係線，方框蓋在線的上面
d.arrow([(432, 108), (512, 108)], "nav", "campus", INK, end=None, start="dia-open")
d.label(492, 92, "1")
d.arrow([(784, 108), (976, 108)], "campus", "graph", INK, end=None, start="dia")
d.label(956, 92, "1")
d.arrow([(580, 180), (580, 300), (128, 300), (128, 340)], "campus", "bld", INK, end=None, start="dia")
d.label(156, 320, "0..*")
d.arrow([(648, 180), (648, 340)], "campus", "room", INK, end=None, start="dia")
d.label(676, 320, "0..*")
d.arrow([(716, 180), (716, 300), (1036, 300), (1036, 340)], "campus", "tt", INK, end=None, start="dia")
d.label(1052, 320, "1")
d.arrow([(256, 420), (532, 420)], "bld", "room", INK, end=None, start="dia-open")
d.label(496, 404, "0..*")
d.arrow([(832, 420), (764, 420)], "tt", "room", INK, dash="4,3", end="open")
d.label(798, 404, "篩選")
d.uml("nav", 40, 40, 392, "service.py", "Navigator",
      ["+ campus: Campus", "- _room_list: list[Room]", "- _room_at: dict[str, Room]"],
      ["+ free_rooms(day, start, length, people, …)", "+ route(origin, goal, finder)",
       "+ nearest(origin, day, start, length, people, …)", "+ plan_tour(start, end, stops, time_limit)",
       "… places(), label(node_id)"], focal=True)
d.uml("campus", 512, 40, 272, "loader.py", "Campus",
      ["+ graph: CampusGraph", "+ buildings: dict[str, Building]", "+ rooms: dict[str, Room]", "+ timetable: Timetable"])
d.uml("graph", 976, 40, 264, "graph.py", "CampusGraph",
      ["- _adj: dict[str, list]", "- _info: dict", "- _edges: list"],
      ["+ add_edge(a, b, cost)", "+ neighbors(node_id): list", "+ heuristic(a, b): float", "+ validate(): list",
       "… add_node(), nodes(), info()"])
d.uml("bld", 40, 340, 216, "models.py", "Building",
      ["- name: str", "- label: str", "- floors: int", "- floor_offset: int", "- rooms: list[Room]"],
      ["+ add_room(room)", "+ local_floor(floor): int"])
d.uml("room", 532, 340, 232, "models.py", "Room",
      ["- room_id: str", "- building: str", "- capacity: int", "- node_id: str", "… floor, capacity_estimated"])
d.uml("tt", 832, 340, 408, "models.py", "Timetable",
      ["- _p: int", "- _slots: dict[str, list]", "- _frozen: bool"],
      ["+ add(room_id, day, start, end)", "+ freeze()", "+ is_free(room_id, day, start, length): bool",
       "+ free_until(room_id, day, start): int", "+ free_rooms(rooms, day, start, length, people, …)"])
d.legend(UML_LEGEND)
d.write("UML class · 交大空教室導航", "UML 類別圖 A：資料模型與服務",
        "Navigator 持有 Campus；Campus 擁有 CampusGraph、Timetable 和所有 Building、Room；Building 持有自己的 Room；Timetable 用 Room 篩出空教室。",
        "02_uml_model.html")

# ======================= 03a 策略模式 UML：找路 PathFinder =======================
d = Diagram("uml-path")
for (sx, ax) in ((420, 640), (720, 720), (1020, 800)):
    pts = [(sx, 232), (sx, 196), (ax, 196), (ax, 160)] if sx != ax else [(sx, 232), (sx, 160)]
    d.arrow(pts, {420: "heap", 720: "list", 1020: "astar"}[sx], "pf", ACCENT, end="tri-accent")
d.arrow([(560, 100), (140, 100), (140, 232)], "pf", "stack", INK, dash="4,3", end="open")
d.label(350, 84, "_rebuild()")
d.arrow([(880, 100), (1000, 100)], "pf", "res", INK, dash="4,3", end="open")
d.label(940, 84, "回傳")
d.arrow([(420, 352), (420, 500), (600, 500)], "heap", "heap_ds", INK, dash="4,3", end="open")
d.arrow([(1020, 352), (1020, 500), (840, 500)], "astar", "heap_ds", INK, dash="4,3", end="open")
d.uml("pf", 560, 40, 320, "pathfinding.py · «abstract»", "PathFinder", ["+ name: str"],
      ["+ find(graph, start, goal): PathResult"], abstract=True, focal=True)
d.uml("res", 1000, 40, 220, "pathfinding.py", "PathResult", ["+ cost: float", "+ path: list", "+ expanded: int"])
d.uml("stack", 40, 232, 200, "structures.py", "Stack", ["- _top: _Node", "- _size: int"],
      ["+ push(item)", "+ pop()", "+ peek()", "+ is_empty(): bool", "+ clear()"])
d.uml("heap", 300, 232, 240, "pathfinding.py", "DijkstraHeap", ['+ name = "Dijkstra(heap)"'], ["+ find(graph, start, goal)"])
d.uml("list", 600, 232, 240, "pathfinding.py", "DijkstraList", ['+ name = "Dijkstra(list)"'], ["+ find(graph, start, goal)"])
d.uml("astar", 900, 232, 240, "pathfinding.py", "AStar", ['+ name = "A*"'], ["+ find(graph, start, goal)"])
d.uml("heap_ds", 600, 416, 240, "structures.py", "MinHeap", ["- _a: list[(key, item)]"],
      ["+ push(key, item)", "+ pop()", "+ peek()", "+ is_empty(): bool"])
d.callout(40, 624, ["DijkstraHeap、AStar 用 MinHeap 拿最小，O((V+E) log V)；DijkstraList 每次線性掃描找最小，O(V²)，所以不連 MinHeap。"])
d.legend(UML_LEGEND)
d.write("UML class · 交大空教室導航", "UML 類別圖 B-1：找路的策略模式（PathFinder）",
        "抽象類別 PathFinder 有 DijkstraHeap、DijkstraList、AStar 三個子類別，find() 都回傳 PathResult；DijkstraHeap 與 AStar 用 MinHeap，路線用 Stack 倒推。",
        "03a_uml_strategy_path.html")

# ======================= 03b 策略模式 UML：多站排序 RouteOrderer =======================
d = Diagram("uml-tour")
for (sx, ax) in ((340, 580), (640, 640), (940, 700)):
    pts = [(sx, 232), (sx, 196), (ax, 196), (ax, 160)] if sx != ax else [(sx, 232), (sx, 160)]
    d.arrow(pts, {340: "bf", 640: "gr", 940: "hk"}[sx], "ro", ACCENT, end="tri-accent")
d.arrow([(760, 100), (1000, 100)], "ro", "res", INK, dash="4,3", end="open")
d.label(880, 84, "回傳")
d.uml("ro", 520, 40, 240, "tour.py · «abstract»", "RouteOrderer", ["+ name: str"], ["+ solve(matrix): TourResult"],
      abstract=True, focal=True)
d.uml("res", 1000, 40, 220, "tour.py", "TourResult", ["+ order: list[int]", "+ cost: float", "+ optimal: bool", "+ timed_out: bool"])
d.uml("bf", 220, 232, 240, "tour.py", "BruteForce", ['+ name = "暴力列舉"', "+ time_limit: float"], ["+ solve(matrix)"])
d.uml("gr", 520, 232, 240, "tour.py", "Greedy", ['+ name = "貪婪法"'], ["+ solve(matrix)"])
d.uml("hk", 820, 232, 240, "tour.py", "HeldKarp", ['+ name = "Held–Karp"'], ["+ solve(matrix)"])
d.callout(40, 432, [
    "BruteForce：遞迴列出所有排列 O(k!·k)，超過 time_limit 秒就停（timed_out）。",
    "Greedy：每次走最近的下一站 O(k²)，不保證最好。　HeldKarp：動態規劃 O(k²·2ᵏ)，保證最好。",
])
d.callout(40, 512, [
    "Navigator.plan_tour() 先用 distance_matrix() 對每個地點跑一次 dijkstra_all 建距離表 matrix，",
    "再讓三種方法各 solve(matrix) 一次，結果包成 TourPlan 給多站行程分頁並排比較。",
])
d.legend(UML_LEGEND)
d.write("UML class · 交大空教室導航", "UML 類別圖 B-2：多站排序的策略模式（RouteOrderer）",
        "抽象類別 RouteOrderer 有 BruteForce、Greedy、HeldKarp 三個子類別，solve(matrix) 都回傳 TourResult。",
        "03b_uml_strategy_tour.html")

# ======================= 04 查詢流程圖 =======================
d = Diagram("flow")
d.zone(40, 40, 780, 588, "F1 查空教室（QueryTab.run_free → Navigator.free_rooms）")
d.zone(860, 40, 380, 588, "F2 畫路線（QueryTab.show_route）")
d.arrow([(180, 176), (180, 236)], "start", "check")
d.arrow([(180, 364), (180, 448)], "check", "err")
d.label(198, 404, "否")
d.arrow([(280, 300), (332, 300), (332, 136), (380, 136)], "check", "tt")
d.label(304, 284, "是")
d.arrow([(580, 184), (580, 228)], "tt", "dij")
d.arrow([(580, 324), (580, 368)], "dij", "until")
d.arrow([(580, 464), (580, 508)], "until", "sort")
d.arrow([(780, 556), (840, 556), (840, 136), (884, 136)], "sort", "route")
d.label(872, 404, "點一間")
d.arrow([(1048, 184), (1048, 228)], "route", "map")
d.node("start", 64, 88, 232, 88, "backend", "選條件", ["我在・星期・從第幾節", "要用幾節・人數・排序"], shape="oval")
d.node("check", 80, 236, 200, 128, "backend", "輸入合法？", shape="diamond")
d.node("err", 64, 448, 232, 88, "backend", "跳出警告視窗", ["QueryTab._error()", "QMessageBox.warning"], shape="oval")
d.node("tt", 380, 88, 400, 96, "focal", "Timetable.free_rooms", ["容量 ≥ 人數、限定大樓（可不限）", "overlaps() 用 lower_bound 二分搜尋"])
d.node("dij", 380, 228, 400, 96, "backend", "dijkstra_all(graph, origin)", ["出發點到每個點的步行秒數"])
d.node("until", 380, 368, 400, 96, "backend", "Timetable.free_until", ["每間空教室：空到第幾節", "一樣用 lower_bound，O(log k)"])
d.node("sort", 380, 508, 400, 96, "backend", "merge_sort（穩定）", ["先依步行秒數：由近到遠", "選「可以用最久」→ 再依 free_until 排"])
d.node("route", 884, 88, 332, 96, "backend", "Navigator.route", ["A*・Dijkstra(heap)・Dijkstra(list)", "三種都跑，比展開點數"])
d.node("map", 884, 228, 332, 88, "backend", "地圖畫出路線", ["MapView.show_result()"], shape="oval")
d.callout(884, 456, ["查完會自動選清單第一列，", "所以一按「查空教室」就先畫出", "到第一間的路線。"])
d.callout(884, 540, ["同時呼叫 Navigator.nearest()：", "提早停止的 Dijkstra 找最近一間，", "寫在地圖下方的說明列。"])
d.legend([("oval", None, "開始／結束"), ("box", ("#ffffff", INK, None), "步驟"), ("diamond", None, "判斷"),
          (*LEG_FOCAL, "核心演算法（二分搜尋）"), (*LEG_ZONE, "功能（F1、F2）")])
d.write("Flowchart · 交大空教室導航", "流程圖：F1 查空教室 → F2 畫路線",
        "使用者選好條件後檢查輸入，Timetable 依容量和二分搜尋篩出空教室，dijkstra_all 算步行秒數，free_until 算可用到第幾節，merge_sort 排序成清單；點一間就用 Navigator.route 找路並畫在地圖上。",
        "04_flow_query.html")

# ======================= 05 資料管線圖 =======================
d = Diagram("pipeline")
d.zone(40, 64, 264, 272, "網路")
d.zone(40, 392, 1200, 236, "主程式不連網：只讀 data/ 的本機檔案", kind="security")
d.arrow([(280, 144), (344, 144)], "e1", "f1", LINK, end="arrow-link")
d.arrow([(280, 272), (344, 272)], "e2", "f2", LINK, end="arrow-link")
d.arrow([(600, 144), (648, 144)], "f1", "raw")
d.arrow([(600, 272), (648, 272)], "f2", "raw")
d.arrow([(888, 208), (936, 208)], "raw", "build")
d.arrow([(1056, 248), (1056, 456)], "build", "out")
d.label(1104, 328, "產生 5 個檔")
d.arrow([(916, 520), (780, 520)], "out", "loader")
d.label(848, 504, "讀 CSV、JSON")
d.arrow([(500, 520), (400, 520)], "loader", "main")
d.label(450, 504, "Campus")
d.node("e1", 64, 104, 216, 80, "external", "交大課程時間表", ["timetable.nycu.edu.tw"])
d.node("e2", 64, 232, 216, 80, "external", "OpenStreetMap", ["overpass-api.de"])
d.node("f1", 344, 104, 256, 80, "backend", "tools/fetch_timetable.py", ["每次請求停 0.7 秒・有快取"])
d.node("f2", 344, 232, 256, 80, "backend", "tools/fetch_osm.py", ["大樓輪廓、道路"])
d.node("raw", 648, 104, 240, 208, "store", "data/ 原始檔",
       ["courses_raw.csv", "osm_campus.json", "buildings.csv（手寫）", "pois.csv（手寫）"])
d.node("build", 936, 168, 240, 80, "focal", "tools/build_data.py", ["只取光復校區 [GF]"])
d.node("out", 916, 456, 280, 128, "store", "data/ 產出檔",
       ["nodes.csv · edges.csv", "rooms.csv · occupancy.csv", "map_shapes.json"])
d.node("loader", 500, 472, 280, 96, "backend", "src/loader.py", ["load_campus() · load_shapes()", "選用：buildings.csv 館名"])
d.node("main", 80, 472, 320, 96, "backend", "main.py", ["Navigator(campus)", "MainWindow(nav, shapes)"])
d.legend([(*LEG_EXT, "外部網站"), (*LEG_BACK, "程式"), (*LEG_STORE, "資料檔"), (*LEG_SEC, "不連網的範圍"),
          ("arrow", (LINK, None, "arrow-link", None), "連網抓資料"), ("arrow", (MUTED, None, "arrow", None), "讀寫本機檔案")])
d.write("Data flow · 交大空教室導航", "資料管線：課程網、OSM → data/ → 主程式",
        "tools/ 的兩支抓取程式從課程網和 OpenStreetMap 下載原始檔，build_data.py 合併手寫的 buildings.csv、pois.csv 產生 4 個 CSV 和 map_shapes.json，主程式只透過 loader 讀這些本機檔案、不連網。",
        "05_pipeline.html")
