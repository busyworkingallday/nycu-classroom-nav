import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math
import unittest

from src.tour import BruteForce, Greedy, HeldKarp, tour_cost
from src.synthetic import make_matrix

INF = math.inf


class TestTour(unittest.TestCase):
    def test_hand_three_stops(self):
        # 0 是起點，1-3 是中間地點，4 是終點。手算最短是 S→2→1→3→T，2+1+1+2 = 6
        M = [[0, 5, 2, 9, 9],
             [5, 0, 1, 1, 5],
             [2, 1, 0, 9, 9],
             [9, 1, 9, 0, 2],
             [9, 5, 9, 2, 0]]
        for cls in (BruteForce, HeldKarp):
            r = cls().solve(M)
            self.assertEqual((r.order, r.cost, r.optimal), ([2, 1, 3], 6, True), cls.__name__)
        self.assertGreaterEqual(Greedy().solve(M).cost, 6)

    def test_random_agree(self):
        greedy_worse = 0
        for k in range(1, 9):
            for seed in range(4):
                M = make_matrix(k, seed=seed * 10 + k)
                b, h, g = BruteForce().solve(M), HeldKarp().solve(M), Greedy().solve(M)
                self.assertAlmostEqual(b.cost, h.cost, places=9)
                self.assertAlmostEqual(h.cost, tour_cost(M, h.order), places=9)
                self.assertEqual(sorted(h.order), list(range(1, k + 1)))
                self.assertGreaterEqual(g.cost + 1e-9, h.cost)
                greedy_worse += g.cost > h.cost + 1e-9
        self.assertGreater(greedy_worse, 0)  # 展示時要看得出貪婪法有時候比較差

    def test_k0_and_s_equals_t(self):
        M = [[0, 7], [7, 0]]
        for cls in (BruteForce, Greedy, HeldKarp):
            self.assertEqual(cls().solve(M).cost, 7)
        M = [[0, 3, 4, 0], [3, 0, 5, 3], [4, 5, 0, 4], [0, 3, 4, 0]]  # 起點和終點是同一個地方
        self.assertEqual(HeldKarp().solve(M).cost, 12)

    def test_unreachable_end(self):
        M = [[0, 1, 1, INF], [1, 0, 1, INF], [1, 1, 0, INF], [INF, INF, INF, 0]]
        for cls in (BruteForce, Greedy, HeldKarp):
            self.assertEqual(cls().solve(M).cost, INF, cls.__name__)

    def test_brute_force_finished_is_not_timeout(self):
        for k in (0, 1):
            r = BruteForce(time_limit=0).solve(make_matrix(k, seed=k))
            self.assertEqual((r.timed_out, r.optimal), (False, True), k)

    def test_brute_force_timeout(self):
        r = BruteForce(time_limit=0).solve(make_matrix(8, seed=1))
        self.assertTrue(r.timed_out)
        self.assertFalse(r.optimal)
        self.assertLess(r.cost, INF)


if __name__ == "__main__":
    unittest.main()
