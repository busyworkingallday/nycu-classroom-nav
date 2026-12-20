import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tempfile
import unittest

import benchmark


class TestBenchmarkQuick(unittest.TestCase):
    def test_quick_writes_csv(self):
        old = benchmark.RESULTS
        with tempfile.TemporaryDirectory() as d:
            benchmark.RESULTS = Path(d)
            try:
                benchmark.main(["--quick"])
            finally:
                benchmark.RESULTS = old
            for name in ("slots.csv", "paths.csv", "tsp.csv"):
                lines = (Path(d) / name).read_text(encoding="utf-8").splitlines()
                self.assertGreater(len(lines), 1, name)


if __name__ == "__main__":
    unittest.main()
