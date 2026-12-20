import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import random
import unittest

from src.sorting import merge_sort, lower_bound, lower_bound_rec, linear_first


class TestSorting(unittest.TestCase):
    def test_merge_sort_matches_and_stable(self):
        rng = random.Random(1)
        for n in (0, 1, 2, 7, 100):
            a = [(rng.randint(0, 5), i) for i in range(n)]
            self.assertEqual(merge_sort(a, key=lambda x: x[0]), sorted(a, key=lambda x: x[0]))
            self.assertEqual(merge_sort(a, key=lambda x: x[0], reverse=True),
                             sorted(a, key=lambda x: x[0], reverse=True))

    def test_three_searches_agree(self):
        rng = random.Random(2)
        ident = lambda x: x
        for n in (0, 1, 5, 50):
            seq = sorted(rng.randint(0, 30) for _ in range(n))
            for t in range(-1, 33):
                want = linear_first(seq, t, ident)
                self.assertEqual(lower_bound(seq, t, ident), want)
                self.assertEqual(lower_bound_rec(seq, t, ident), want)


if __name__ == "__main__":
    unittest.main()
