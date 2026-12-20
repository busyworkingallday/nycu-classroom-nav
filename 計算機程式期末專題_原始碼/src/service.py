"""功能入口 Navigator，提供查空教室、找最近的空教室和多站行程三個功能。介面只呼叫這裡。"""
import math
import time

from .pathfinding import FINDERS, dijkstra_all, nearest_target, path_from
from .sorting import merge_sort
from .tour import BruteForce, Greedy, HeldKarp, distance_matrix

INF = math.inf


class NearestResult:
    """找最近空教室的結果：哪一間、要走幾秒、路線、三種找路方法各展開幾個點，以及所有空教室（地圖上標綠色用）。"""

    def __init__(self, room, seconds, path, expanded, free_rooms):
        self.room = room
        self.seconds = seconds
        self.path = path
        self.expanded = expanded
        self.free_rooms = free_rooms


class TourPlan:
    """多站行程裡一種方法的結果：方法名稱、走訪順序、總秒數、每一段的路線、花了幾毫秒、是否保證最短、有沒有超時。"""

    def __init__(self, name, order, cost, legs, ms, optimal, timed_out):
        self.name = name
        self.order = order
        self.cost = cost
        self.legs = legs
        self.ms = ms
        self.optimal = optimal
        self.timed_out = timed_out


class Navigator:
    """把資料和演算法組成三個功能。輸入有錯時丟 ValueError 或回傳 None，讓介面可以顯示訊息，不會整個當掉。"""

    def __init__(self, campus):
        """接上載入好的資料，整理出教室清單，以及每個地圖點對應哪間教室。"""
        self.campus = campus
        self._room_list = list(campus.rooms.values())
        self._room_at = {r.node_id: r for r in self._room_list}

    def places(self):
        """列出可以選的地點和顯示名稱，給「我在哪」和多站行程的選單用。全校地圖列大樓、餐廳和自習區；沒有大樓點的小地圖改列教室。"""
        g = self.campus.graph
        blds = g.nodes(kind="building")
        out = [(n, self.label(n)) for n in blds] if blds else [(r.node_id, r.room_id) for r in self._room_list]
        return out + [(n, n) for n in g.nodes(kind="poi")]

    def label(self, node_id):
        """地圖上一個點的顯示名稱，大樓顯示成「ED 工程四館」，教室顯示代碼。"""
        if node_id in self._room_at:
            return self._room_at[node_id].room_id
        building, _, _, _, kind = self.campus.graph.info(node_id)
        b = self.campus.buildings.get(building)
        if kind == "building":
            return f"{building} {b.label}" if b and b.label != building else building
        return node_id

    def _check_node(self, node_id):
        if not self.campus.graph.has_node(node_id):
            raise ValueError(f"地圖上沒有這個地點：{node_id}")

    def free_rooms(self, day, start, length, people, origin=None, building=None, order="near"):
        """查空教室：回傳符合條件的教室，附上走過去的秒數和可以用到第幾節。

        有給出發點才算步行秒數，沒給就是 None。order="near" 由近到遠排；order="long" 可以用最久的排前面，
        一樣久的再由近到遠。做法是先依距離排、再依可用時間排，因為 merge sort 穩定，第一次排的順序會留下來。
        「可以用到第幾節」是當天下一堂課開始的節次索引，之後都沒課就是 len(PERIODS)。
        時間複雜度：O(R log k + R log R)，有 origin 再加 O((V + E) log V)
        空間複雜度：O(R + V)
        """
        if order not in ("near", "long"):
            raise ValueError(f"不認得的排序方式：{order}")
        tt = self.campus.timetable
        free = tt.free_rooms(self._room_list, day, start, length, people, building)
        dist = None
        if origin is not None:
            self._check_node(origin)
            dist, _ = dijkstra_all(self.campus.graph, origin)
        rows = [(r, dist.get(r.node_id, INF) if dist is not None else None,
                 tt.free_until(r.room_id, day, start)) for r in free]
        if dist is not None:
            rows = merge_sort(rows, key=lambda x: x[1])
        if order == "long":
            rows = merge_sort(rows, key=lambda x: x[2], reverse=True)
        return rows

    def route(self, origin, goal, finder="A*"):
        """算從 origin 走到 goal 的路線，並回傳三種找路方法各展開幾個點。在介面上點清單裡的教室時會用到。

        時間複雜度：O((V + E) log V)，DijkstraList 是 O(V^2)
        空間複雜度：O(V + E)
        """
        self._check_node(origin)
        self._check_node(goal)
        if finder not in FINDERS:
            raise ValueError(f"不認得的找路方法：{finder}")
        results = {name: f.find(self.campus.graph, origin, goal) for name, f in FINDERS.items()}
        return results[finder], {name: r.expanded for name, r in results.items()}

    def nearest(self, origin, day, start, length, people, finder="A*"):
        """找從 origin 走過去最近的空教室和路線。沒有空教室或都走不到就回傳 None。

        時間複雜度：O(R log k + (V + E) log V)，再加三種方法各找一次路（DijkstraList 是 O(V^2)）
        空間複雜度：O(R + V + E)
        """
        self._check_node(origin)
        if finder not in FINDERS:
            raise ValueError(f"不認得的找路方法：{finder}")
        free = self.campus.timetable.free_rooms(self._room_list, day, start, length, people)
        targets = {r.node_id for r in free}
        g = self.campus.graph
        hit = nearest_target(g, origin, lambda u: u in targets)
        if hit is None:
            return None
        goal = hit.path[-1]
        results = {name: f.find(g, origin, goal) for name, f in FINDERS.items()}
        return NearestResult(self._room_at[goal], hit.cost, results[finder].path,
                             {name: r.expanded for name, r in results.items()}, free)

    def plan_tour(self, start, end, stops, time_limit=5.0):
        """多站行程：從起點經過 2-8 個地點再到終點，用三種方法各排一次順序。

        時間複雜度：O(k (V + E) log V + k! * k + k^2 * 2^k)（距離表＋暴力法，暴力法有時間上限＋Held-Karp）
        空間複雜度：O(k V + k * 2^k)
        """
        self._check_node(start)
        self._check_node(end)
        mid = []
        for s in stops:
            self._check_node(s)
            if s != start and s != end and s not in mid:
                mid.append(s)
        if not 2 <= len(mid) <= 8:
            raise ValueError(f"中間地點要 2-8 個（去掉重複和起終點後有 {len(mid)} 個）")
        points = [start] + mid + [end]
        matrix, prevs = distance_matrix(self.campus.graph, points)
        plans = []
        for orderer in (BruteForce(time_limit), Greedy(), HeldKarp()):
            t0 = time.perf_counter()
            res = orderer.solve(matrix)
            ms = (time.perf_counter() - t0) * 1000
            seq = [0] + res.order + [len(points) - 1]
            legs = [path_from(prevs[a], points[a], points[b]) if matrix[a][b] < INF else []
                    for a, b in zip(seq, seq[1:])]
            plans.append(TourPlan(orderer.name, [points[j] for j in res.order], res.cost,
                                  legs, ms, res.optimal, res.timed_out))
        return plans
