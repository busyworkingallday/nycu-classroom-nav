"""多站行程：起點 S 和終點 T 固定，決定中間地點的走訪順序（TSP 的變形）。有暴力、貪婪、Held-Karp 三種方法。

距離表 M 的編號：0 是 S，1 到 k 是中間地點，k+1 是 T。
"""
import math
import time
from abc import ABC, abstractmethod

from .pathfinding import dijkstra_all

INF = math.inf


def distance_matrix(graph, points):
    """建立距離表：每個地點各跑一次 Dijkstra。points 第一個是 S、最後一個是 T。

    一起回傳每個地點的 prev，之後畫每一段路線時直接倒推，不用再跑一次。
    時間複雜度：O(n (V + E) log V)（n = len(points) = k + 2）
    空間複雜度：O(n^2 + n V)
    """
    matrix, prevs = [], []
    for p in points:
        dist, prev = dijkstra_all(graph, p)
        matrix.append([dist.get(q, INF) for q in points])
        prevs.append(prev)
    return matrix, prevs


class TourResult:
    """排順序的結果：order 是中間地點的走訪順序，cost 是總秒數，optimal 表示是否保證最短，timed_out 表示有沒有超時。"""

    def __init__(self, order, cost, optimal, timed_out=False):
        self.order = order
        self.cost = cost
        self.optimal = optimal
        self.timed_out = timed_out

    def __repr__(self):
        return f"TourResult({self.order}, {self.cost}, optimal={self.optimal}, timed_out={self.timed_out})"


def tour_cost(matrix, order):
    """算從 S 依 order 走完再到 T 的總秒數。"""
    last, total = 0, 0
    for j in order:
        total += matrix[last][j]
        last = j
    return total + matrix[last][len(matrix) - 1]


class RouteOrderer(ABC):
    """所有排順序方法的共同介面，子類別實作 solve。"""

    name = ""

    @abstractmethod
    def solve(self, matrix):
        """排出中間地點的走訪順序。"""


class BruteForce(RouteOrderer):
    """暴力法：用遞迴列出所有順序，一個一個算總秒數。超過 time_limit 秒就停，回傳目前最好的。"""

    name = "暴力列舉"

    def __init__(self, time_limit=5.0):
        """設定最多可以跑幾秒。"""
        self.time_limit = time_limit

    def solve(self, matrix):
        """列出所有順序，找總秒數最少的。時間複雜度：O(k! * k)；空間複雜度：O(k)，遞迴深度和目前的排列"""
        k = len(matrix) - 2
        deadline = time.perf_counter() + self.time_limit
        best = {"order": list(range(1, k + 1)), "cost": INF, "timed_out": False}
        used = [False] * (k + 2)
        cur = []

        def permute():
            if best["timed_out"]:
                return
            if len(cur) == k:
                c = tour_cost(matrix, cur)
                if c < best["cost"]:
                    best["order"], best["cost"] = list(cur), c
                return
            for j in range(1, k + 1):
                if not used[j]:
                    # 已經有一個完整的順序、又還有沒試的分支，才算超時
                    if best["cost"] < INF and time.perf_counter() > deadline:
                        best["timed_out"] = True
                        return
                    used[j] = True
                    cur.append(j)
                    permute()
                    cur.pop()
                    used[j] = False

        permute()
        if best["cost"] == INF:  # 全部都走不到時，還是回傳一個順序
            best["cost"] = tour_cost(matrix, best["order"])
        return TourResult(best["order"], best["cost"], not best["timed_out"], best["timed_out"])


class Greedy(RouteOrderer):
    """貪婪法：每次都走到還沒去過、離現在最近的地點。很快，但不保證最短。"""

    name = "貪婪法"

    def solve(self, matrix):
        """從起點開始，每次走到最近的下一個地點。時間複雜度：O(k^2)；空間複雜度：O(k)"""
        k = len(matrix) - 2
        visited = [False] * (k + 2)
        order, last = [], 0
        for _ in range(k):
            nxt, best = None, INF
            for j in range(1, k + 1):
                if not visited[j] and (nxt is None or matrix[last][j] < best):
                    nxt, best = j, matrix[last][j]
            visited[nxt] = True
            order.append(nxt)
            last = nxt
        return TourResult(order, tour_cost(matrix, order), False)


class HeldKarp(RouteOrderer):
    """Held-Karp 動態規劃：dp[mask][j] 是從 S 出發、走過 mask 裡的地點、最後停在 j 的最少秒數。"""

    name = "Held-Karp"

    def solve(self, matrix):
        """填 dp 表，再從終點倒推出最短的順序。時間複雜度：O(k^2 * 2^k)；空間複雜度：O(k * 2^k)"""
        k = len(matrix) - 2
        t = k + 1
        if k == 0:
            return TourResult([], matrix[0][t], True)
        full = (1 << k) - 1
        # 第 j 個中間點對應 mask 的第 j-1 個 bit
        dp = [[INF] * (k + 1) for _ in range(full + 1)]
        parent = [[0] * (k + 1) for _ in range(full + 1)]
        for j in range(1, k + 1):
            dp[1 << (j - 1)][j] = matrix[0][j]
        for mask in range(1, full + 1):
            for j in range(1, k + 1):
                cur = dp[mask][j]
                if cur == INF or not mask & (1 << (j - 1)):
                    continue
                for n in range(1, k + 1):
                    bit = 1 << (n - 1)
                    if mask & bit:
                        continue
                    nm = mask | bit
                    if cur + matrix[j][n] < dp[nm][n]:
                        dp[nm][n] = cur + matrix[j][n]
                        parent[nm][n] = j
        last, best = 1, INF
        for j in range(1, k + 1):
            if dp[full][j] + matrix[j][t] < best:
                last, best = j, dp[full][j] + matrix[j][t]
        if best == INF:  # 全部都走不到
            return TourResult(list(range(1, k + 1)), INF, True)
        order, mask = [], full
        while last:
            order.append(last)
            prev = parent[mask][last]
            mask ^= 1 << (last - 1)
            last = prev
        order.reverse()
        return TourResult(order, best, True)

