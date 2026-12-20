import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ast
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent
SRC_FILES = sorted((ROOT / "src").glob("*.py"))
CORE = [p for p in SRC_FILES if p.name != "gui.py"]
BANNED_MODULES = {"heapq", "collections", "queue", "bisect", "itertools", "networkx",
                  "random", "urllib", "requests", "PyQt6"}
BANNED_CALLS = {"sorted", "min", "max"}
BANNED_ATTRS = {"sort", "sortItems", "setSortingEnabled"}
RANDOM_OK = {"synthetic.py"}  # synthetic.py 產生假資料要用 random


def banned_usage(source):
    """找出 import 了不該用的模組，或呼叫 sorted、min、max、.sort() 的地方，回傳行號和說明。"""
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""] if node.level == 0 else []
        else:
            names = []
        for n in names:
            if n.split(".")[0] in BANNED_MODULES:
                out.append((node.lineno, f"import {n}"))
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in BANNED_CALLS:
                out.append((node.lineno, f"呼叫 {f.id}()"))
            elif isinstance(f, ast.Attribute) and f.attr in BANNED_ATTRS:
                out.append((node.lineno, f"呼叫 .{f.attr}()"))
    return out


def src_import_usage(source):
    """找出用 import src... 寫法（而不是相對 import）的地方，回傳行號和模組名稱。"""
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names
                    if a.name.split(".")[0] == "src"]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                and (node.module or "").split(".")[0] == "src":
            out.append((node.lineno, node.module))
    return out


class TestHardRules(unittest.TestCase):
    def test_core_no_banned_imports_or_calls(self):
        errs = []
        for p in CORE:
            for line, what in banned_usage(p.read_text(encoding="utf-8")):
                if p.name in RANDOM_OK and what == "import random":
                    continue
                errs.append(f"{p.name}:{line} {what}")
        self.assertEqual(errs, [], "\n".join(errs))

    def test_gui_only_banned_sorting(self):
        p = ROOT / "src" / "gui.py"
        if not p.exists():
            self.skipTest("gui.py 還沒寫")
        errs = [f"gui.py:{l} {w}" for l, w in banned_usage(p.read_text(encoding="utf-8"))
                if not w.startswith("import PyQt6")]
        self.assertEqual(errs, [], "\n".join(errs))

    def test_core_import_does_not_load_pyqt6(self):
        mods = ", ".join(f"src.{p.stem}" for p in CORE if p.stem != "__init__")
        code = (f"import sys, {mods}\n"
                "bad = [m for m in sys.modules if m == 'PyQt6' or m.startswith('PyQt6.')]\n"
                "assert not bad, bad\n")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_no_hardcoded_absolute_paths(self):
        errs = []
        extra = [ROOT / n for n in ("main.py", "benchmark.py") if (ROOT / n).exists()]
        for p in SRC_FILES + extra:
            text = p.read_text(encoding="utf-8")
            for bad in ("/Users/", "/home/", "C:\\"):
                if bad in text:
                    errs.append(f"{p.name} 含 {bad!r}")
        self.assertEqual(errs, [], "\n".join(errs))

    def test_src_uses_relative_imports(self):
        errs = []
        for p in SRC_FILES:
            for line, name in src_import_usage(p.read_text(encoding="utf-8")):
                errs.append(f"{p.name}:{line} {name}")
        self.assertEqual(errs, [], "\n".join(errs))


class TestCheckersCatch(unittest.TestCase):
    """確認上面幾個檢查函式真的抓得到違規，也不會誤判。"""

    def test_catches(self):
        for s in ("import heapq", "x = sorted(a)", "a.sort()", "from collections import deque",
                  "m = min(a)", "import PyQt6.QtCore", "from itertools import permutations",
                  "import random", "import urllib.request", "t.sortItems(0)",
                  "t.setSortingEnabled(True)"):
            self.assertTrue(banned_usage(s), s)
        self.assertTrue(src_import_usage("from src.x import y"))
        self.assertTrue(src_import_usage("import src.x"))

    def test_no_false_positive(self):
        self.assertEqual(banned_usage("def sort(l): pass\nsort(a)"), [])
        self.assertEqual(src_import_usage("from .x import y"), [])


if __name__ == "__main__":
    unittest.main()
