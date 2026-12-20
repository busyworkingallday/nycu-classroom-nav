import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unittest

from src.graph import CampusGraph
from src.synthetic import make_campus


class TestGraph(unittest.TestCase):
    def tiny(self):
        g = CampusGraph()
        g.add_node("a", "A", 1, 0, 0, "hall")
        g.add_node("b", "A", 1, 14, 0, "room")
        return g

    def test_ok(self):
        g = self.tiny()
        g.add_edge("a", "b", 10)
        self.assertEqual(g.validate(), [])

    def test_cost_too_small(self):
        g = self.tiny()
        g.add_edge("a", "b", 9)
        self.assertTrue(any("小於估計值" in p for p in g.validate()))

    def test_unreachable(self):
        g = self.tiny()
        self.assertTrue(any("走不到" in p for p in g.validate()))

    def test_floor_min_cost_from_data(self):
        g = self.tiny()
        g.add_node("c", "A", 3, 0, 0, "stair")
        g.add_edge("a", "b", 10)
        g.add_edge("a", "c", 50)
        self.assertEqual(g.floor_min_cost(), 25)
        self.assertEqual(g.heuristic("b", "c"), 10 + 2 * 25)

    def test_floor_min_cost_cache_and_floor(self):
        g = self.tiny()
        g.add_node("c", "A", 2, 0, 0, "stair")
        g.add_edge("a", "b", 10)
        g.add_edge("a", "c", 40)
        self.assertEqual(g.floor_min_cost(), 40)
        g.add_node("d", "A", 2, 14, 0, "stair")
        g.add_edge("b", "d", 15)  # 加了新的路要重新計算
        self.assertEqual(g.floor_min_cost(), 15)
        g.add_node("e", "A", 3, 50, 0, "stair")
        g.add_edge("d", "e", 1)  # 1 - 36/1.4 是負的，所以取 0
        self.assertEqual(g.floor_min_cost(), 0)

    def test_bad_input(self):
        g = self.tiny()
        with self.assertRaises(ValueError):
            g.add_node("a", "A", 1, 0, 0, "hall")
        with self.assertRaises(ValueError):
            g.add_edge("a", "zz", 1)
        for bad in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                g.add_edge("a", "b", bad)
        with self.assertRaises(ValueError):
            g.add_node("n", "A", 1, float("nan"), 0, "hall")

    def test_synthetic_passes_validate(self):
        for args in ((1, 1, 1), (1, 3, 4), (3, 4, 6)):
            g = make_campus(*args, seed=7)
            self.assertEqual(g.validate(), [], args)


if __name__ == "__main__":
    unittest.main()
