import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math
import random
import unittest

from src.loader import load_campus
from src.pathfinding import (FINDERS, AStar, DijkstraHeap, dijkstra_all, nearest_target,
                             nearest_by_repeat)
from src.synthetic import make_campus
from src.graph import CampusGraph

MINI = Path(__file__).resolve().parent / "fixtures" / "mini"
# 答案是手算的（地圖在 fixtures/mini/edges.csv），從 A1_h1 出發
HAND = {"A1_h1": 0, "A1_r101": 10, "A1_st": 20, "A1_r102": 28, "A2_st": 50, "A2_r201": 59}


class TestPathfinding(unittest.TestCase):
    def setUp(self):
        self.g = load_campus(MINI).graph

    def test_hand_computed(self):
        dist, _ = dijkstra_all(self.g, "A1_h1")
        self.assertEqual(dist, HAND)
        for f in FINDERS.values():
            for goal, d in HAND.items():
                r = f.find(self.g, "A1_h1", goal)
                self.assertEqual(r.cost, d, (f.name, goal))
                self.assertEqual(r.path[0], "A1_h1")
                self.assertEqual(r.path[-1], goal)
        self.assertEqual(AStar().find(self.g, "A1_h1", "A2_r201").path,
                         ["A1_h1", "A1_st", "A2_st", "A2_r201"])

    def test_path_cost_matches(self):
        r = DijkstraHeap().find(self.g, "A1_r101", "A2_r201")
        w = {(a, b): c for a, b, c in self.g.edges()}
        w.update({(b, a): c for (a, b), c in list(w.items())})
        self.assertEqual(sum(w[e] for e in zip(r.path, r.path[1:])), r.cost)

    def test_start_equals_goal(self):
        for f in FINDERS.values():
            r = f.find(self.g, "A1_st", "A1_st")
            self.assertEqual((r.cost, r.path), (0, ["A1_st"]), f.name)

    def test_unreachable(self):
        g = CampusGraph()
        g.add_node("a", "A", 1, 0, 0, "hall")
        g.add_node("b", "A", 1, 5, 0, "hall")
        for f in FINDERS.values():
            r = f.find(g, "a", "b")
            self.assertEqual((r.cost, r.path), (math.inf, []), f.name)
        self.assertIsNone(nearest_target(g, "a", lambda u: u == "b"))

    def test_all_pairs_on_small_synthetic(self):
        g = make_campus(2, 3, 4, seed=2)
        for s in g.nodes():
            dist, _ = dijkstra_all(g, s)
            for t in g.nodes():
                for f in FINDERS.values():
                    self.assertEqual(f.find(g, s, t).cost, dist[t], (f.name, s, t))

    def test_expanded_skips_stale(self):
        # 手算：A1_r102 先以 35 秒放進 heap，之後更新成 28 秒；35 秒那筆過時的紀錄拿出來時不能算展開
        self.assertEqual(DijkstraHeap().find(self.g, "A1_h1", "A2_r201").expanded, 6)
        self.assertEqual(AStar().find(self.g, "A1_h1", "A2_r201").expanded, 6)
        # 加一個走不到的點當終點：三種方法都要把走得到的 6 個點各展開一次，過時的紀錄不算
        self.g.add_node("island", "A", 1, 99, 99, "hall")
        for f in FINDERS.values():
            self.assertEqual(f.find(self.g, "A1_h1", "island").expanded, 6, f.name)

    def test_three_agree_on_synthetic(self):
        rng = random.Random(5)
        g = make_campus(3, 4, 6, seed=11)
        nodes = g.nodes()
        for _ in range(40):
            s, t = rng.choice(nodes), rng.choice(nodes)
            costs = {f.name: f.find(g, s, t).cost for f in FINDERS.values()}
            self.assertEqual(len(set(costs.values())), 1, costs)
            exp = {f.name: f.find(g, s, t).expanded for f in FINDERS.values()}
            self.assertLessEqual(exp["A*"], exp["Dijkstra(heap)"])

    def test_nearest_equals_repeat(self):
        rng = random.Random(6)
        g = make_campus(2, 3, 5, seed=3)
        rooms = g.nodes(kind="room")
        for _ in range(20):
            s = rng.choice(g.nodes())
            targets = set(rng.sample(rooms, 4))
            a = nearest_target(g, s, lambda u: u in targets)
            b = nearest_by_repeat(DijkstraHeap(), g, s, targets)
            self.assertEqual(a.cost, b.cost)
        r = nearest_target(g, rooms[0], lambda u: u == rooms[0])
        self.assertEqual((r.cost, r.path), (0, [rooms[0]]))


if __name__ == "__main__":
    unittest.main()
