"""校園步行地圖：用鄰接串列存的無向圖，也負責 A* 的估計值和地圖資料檢查。"""
import math

from .structures import Queue

WALK_SPEED_MAX = 1.4  # 公尺/秒。故意比正常走路快，A* 的估計值才不會高估
WALK_SPEED_NORMAL = 1.2  # 公尺/秒，一般走路速度。只用來把秒數換算成大約幾公尺，顯示在畫面上
_EPS = 1e-9


class CampusGraph:
    """用鄰接串列存的校園地圖。每個點對應一串 (鄰居, cost)，cost 是走過去的秒數；座標以公尺為單位。"""

    def __init__(self):
        self._adj = {}
        self._info = {}
        self._edges = []
        self._fmc = None

    def add_node(self, node_id, building, floor, x, y, kind):
        """加入一個點。id 重複的話丟 ValueError。"""
        if node_id in self._info:
            raise ValueError(f"節點重複：{node_id}")
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"座標要是有限的數：{node_id}")
        self._info[node_id] = (building, floor, x, y, kind)
        self._adj[node_id] = []

    def add_edge(self, a, b, cost):
        """加入一條雙向的路。端點不存在或 cost 小於 0 就丟 ValueError。"""
        if a not in self._info or b not in self._info:
            raise ValueError(f"edge 端點不存在：{a}-{b}")
        if not 0 <= cost < math.inf:  # 這樣寫的話，cost 是 nan 或無限大也會被擋下
            raise ValueError(f"cost 要是 0 以上的有限數：{a}-{b}")
        self._adj[a].append((b, cost))
        self._adj[b].append((a, cost))
        self._edges.append((a, b, cost))
        self._fmc = None

    def has_node(self, node_id):
        return node_id in self._info

    def neighbors(self, node_id):
        """回傳這個點的鄰居和走過去的秒數。

        時間複雜度：O(1)，回傳的是內部的 list，呼叫的人不要改它
        空間複雜度：O(1)
        """
        return self._adj[node_id]

    def info(self, node_id):
        """回傳這個點的大樓、樓層、座標和種類。"""
        return self._info[node_id]

    def nodes(self, kind=None, building=None, floor=None):
        """依條件篩出點的 id，順序和加入時一樣。

        時間複雜度：O(V)
        空間複雜度：O(V)
        """
        return [n for n, (b, f, _, _, k) in self._info.items()
                if (kind is None or k == kind)
                and (building is None or b == building)
                and (floor is None or f == floor)]

    def edges(self):
        """回傳所有的路，畫地圖時用。

        時間複雜度：O(E)
        空間複雜度：O(E)
        """
        return list(self._edges)

    def __len__(self):
        return len(self._info)

    def _flat_seconds(self, a, b):
        """兩點的直線距離除以最快的走路速度，算出最少要幾秒。"""
        _, _, xa, ya, _ = self._info[a]
        _, _, xb, yb, _ = self._info[b]
        return math.hypot(xa - xb, ya - yb) / WALK_SPEED_MAX

    def floor_min_cost(self):
        """從資料算出每上下一層最少要多花幾秒：看所有跨樓層的路，扣掉平面距離的秒數後除以樓層差，取最小值，最少是 0。

        時間複雜度：O(E)（算過就記住，加 edge 才重算）
        空間複雜度：O(1)
        """
        if self._fmc is None:
            best = None
            for a, b, cost in self._edges:
                df = abs(self._info[a][1] - self._info[b][1])
                if df:
                    v = (cost - self._flat_seconds(a, b)) / df
                    if best is None or v < best:
                        best = v
            self._fmc = best if best is not None and best > 0 else 0.0
        return self._fmc

    def heuristic(self, a, b):
        """A* 的估計值：直線距離除以 1.4 公尺/秒，再加上樓層差乘每層最少秒數。這個值不會比實際走的時間長。

        時間複雜度：O(1)（floor_min_cost 已算好時）
        空間複雜度：O(1)
        """
        df = abs(self._info[a][1] - self._info[b][1])
        return self._flat_seconds(a, b) + df * self.floor_min_cost()

    def validate(self):
        """檢查地圖資料，回傳發現的問題，清單是空的才算通過。檢查兩件事：每條路的秒數都不小於估計值，以及用 BFS 確認每個點都走得到。

        時間複雜度：O(V + E)
        空間複雜度：O(V)
        """
        problems = []
        for a, b, cost in self._edges:
            h = self.heuristic(a, b)
            if cost + _EPS < h:
                problems.append(f"edge {a}-{b} cost {cost} 小於估計值 {h:.2f}")
        if self._info:
            start = next(iter(self._info))
            seen = {start}
            q = Queue()
            q.enqueue(start)
            while not q.is_empty():
                u = q.dequeue()
                for v, _ in self._adj[u]:
                    if v not in seen:
                        seen.add(v)
                        q.enqueue(v)
            for n in self._info:
                if n not in seen:
                    problems.append(f"走不到：{n}")
        return problems
