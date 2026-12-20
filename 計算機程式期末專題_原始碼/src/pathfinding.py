"""找路：PathFinder 抽象類別和三種找路方法（Dijkstra 配 heap、Dijkstra 線性找最小、A*），以及找最近的目標。"""
import math
from abc import ABC, abstractmethod

from .structures import MinHeap, Stack

INF = math.inf


class PathResult:
    """找路的結果：cost 是總秒數，path 是經過的點，expanded 是展開了幾個點。走不到時 cost 是 inf、path 是空的。"""

    def __init__(self, cost, path, expanded):
        self.cost = cost
        self.path = path
        self.expanded = expanded

    def __repr__(self):
        return f"PathResult(cost={self.cost}, path={self.path}, expanded={self.expanded})"


def _rebuild(prev, start, goal):
    """用 Stack 從終點沿著 prev 往回推到起點，再倒出來得到從起點到終點的路線。"""
    s = Stack()
    u = goal
    while u != start:
        s.push(u)
        u = prev[u]
    s.push(start)
    path = []
    while not s.is_empty():
        path.append(s.pop())
    return path


class PathFinder(ABC):
    """所有找路方法的共同介面。子類別實作 find，終點一被拿出來就停。"""

    name = ""

    @abstractmethod
    def find(self, graph, start, goal):
        """回傳從 start 走到 goal 的最短路線。"""


class DijkstraHeap(PathFinder):
    """Dijkstra，用自己寫的 MinHeap 拿出目前最近的點。"""

    name = "Dijkstra(heap)"

    def find(self, graph, start, goal):
        """用 heap 版 Dijkstra 找最短路。時間複雜度：O((V + E) log V)；空間複雜度：O(V + E)，heap 裡可能有過時的紀錄"""
        return _dijkstra_until(graph, start, lambda u: u == goal)


class DijkstraList(PathFinder):
    """Dijkstra 的對照版本：不用 heap，每次把還沒確定的點全部看一遍找最近的。"""

    name = "Dijkstra(list)"

    def find(self, graph, start, goal):
        """用線性找最小的 Dijkstra 找最短路。時間複雜度：O(V^2)；空間複雜度：O(V)"""
        dist = {start: 0}
        prev = {}
        done = set()
        expanded = 0
        while True:
            u, best = None, INF
            for v, d in dist.items():  # 一個一個看，找還沒確定的點裡距離最小的
                if v not in done and d < best:
                    u, best = v, d
            if u is None:
                return PathResult(INF, [], expanded)
            done.add(u)
            expanded += 1
            if u == goal:
                return PathResult(best, _rebuild(prev, start, goal), expanded)
            for v, w in graph.neighbors(u):
                if v not in done and best + w < dist.get(v, INF):
                    dist[v] = best + w
                    prev[v] = u


class AStar(PathFinder):
    """A*：heap 依 f = g + h 排序，g 是已走的秒數，h 是到終點的估計值（不會高估）。"""

    name = "A*"

    def find(self, graph, start, goal):
        """用 A* 找最短路。時間複雜度：最差 O((V + E) log V)，通常展開的點比 Dijkstra 少；空間複雜度：O(V + E)"""
        dist = {start: 0}
        prev = {}
        heap = MinHeap()
        heap.push(graph.heuristic(start, goal), (0, start))
        expanded = 0
        while not heap.is_empty():
            _, (g, u) = heap.pop()
            if g > dist[u]:  # heap 裡過時的紀錄要跳過。這裡要比 g，比 f 的話每個點都會被跳過
                continue
            expanded += 1
            if u == goal:
                return PathResult(g, _rebuild(prev, start, goal), expanded)
            for v, w in graph.neighbors(u):
                ng = g + w
                if ng < dist.get(v, INF):
                    dist[v] = ng
                    prev[v] = u
                    heap.push(ng + graph.heuristic(v, goal), (ng, v))
        return PathResult(INF, [], expanded)


FINDERS = {f.name: f for f in (DijkstraHeap(), DijkstraList(), AStar())}


def dijkstra_all(graph, source):
    """從 source 對整張地圖跑 Dijkstra，回傳每個點的最短秒數和前一個點。走不到的點不會出現在 dist 裡。

    時間複雜度：O((V + E) log V)
    空間複雜度：O(V + E)
    """
    dist = {source: 0}
    prev = {}
    done = set()
    heap = MinHeap()
    heap.push(0, source)
    while not heap.is_empty():
        c, u = heap.pop()
        if u in done:
            continue
        done.add(u)
        for v, w in graph.neighbors(u):
            if c + w < dist.get(v, INF):
                dist[v] = c + w
                prev[v] = u
                heap.push(c + w, v)
    return dist, prev


def path_from(prev, start, goal):
    """用 dijkstra_all 算好的 prev 倒推出路線，多站行程的每一段都用這個。

    時間複雜度：O(路線長度)
    空間複雜度：O(路線長度)
    """
    return _rebuild(prev, start, goal)


def _dijkstra_until(graph, start, is_target):
    """Dijkstra 配 MinHeap，拿出的第一個符合 is_target 的點就停。找不到時 cost 是 inf。"""
    dist = {start: 0}
    prev = {}
    heap = MinHeap()
    heap.push(0, start)
    expanded = 0
    while not heap.is_empty():
        c, u = heap.pop()
        if c > dist[u]:  # heap 裡過時的紀錄，跳過，不算展開
            continue
        expanded += 1
        if is_target(u):
            return PathResult(c, _rebuild(prev, start, u), expanded)
        for v, w in graph.neighbors(u):
            if c + w < dist.get(v, INF):
                dist[v] = c + w
                prev[v] = u
                heap.push(c + w, v)
    return PathResult(INF, [], expanded)


def nearest_target(graph, start, is_target):
    """找最近的目標：Dijkstra 由近到遠拿點，第一個符合 is_target 的就是最近的。找不到回傳 None。

    時間複雜度：最差 O((V + E) log V)，目標近時提早停
    空間複雜度：O(V + E)
    """
    r = _dijkstra_until(graph, start, is_target)
    return r if r.path else None


def nearest_by_repeat(finder, graph, start, targets):
    """對照用的做法：每個目標各找一次路，再挑最近的。全部走不到回傳 None。

    時間複雜度：R × finder 的時間（R = 目標數）
    空間複雜度：O(V + E)
    """
    best = None
    for t in targets:
        r = finder.find(graph, start, t)
        if r.path and (best is None or r.cost < best.cost):
            best = r
    return best
