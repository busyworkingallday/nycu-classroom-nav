"""效能比較：時段查詢、找路、多站排序三組實驗。結果存成 results/*.csv，有裝 matplotlib 的話再畫成 results/*.png。

用法：python benchmark.py          完整規模（幾分鐘）
      python benchmark.py --quick  小規模（測試用，幾秒）
"""
import csv
import random
import sys
import time
from pathlib import Path

from src.models import overlaps
from src.pathfinding import FINDERS
from src.synthetic import make_campus, make_matrix, make_slots
from src.tour import BruteForce, Greedy, HeldKarp

RESULTS = Path(__file__).resolve().parent / "results"
TOO_LONG = "太久"


def _write(name, header, rows):
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def bench_slots(ks, queries=1000):
    """每間教室放 k 個時段，binary search 和線性搜尋各查 queries 次，記錄總共幾毫秒。"""
    rows = []
    for k in ks:
        slots = make_slots(k, seed=k)
        rng = random.Random(k)
        hi = slots[-1][1] + 3
        qs = [rng.randint(0, hi) for _ in range(queries)]
        row = [k]
        for method in ("binary", "linear"):
            t0 = time.perf_counter()
            for s in qs:
                overlaps(slots, s, s + 1, method)
            row.append(round((time.perf_counter() - t0) * 1000, 3))
        rows.append(row)
    _write("slots.csv", ["k", "binary_ms", "linear_ms"], rows)
    return rows


def bench_paths(sizes, pairs=20, list_limit=30.0):
    """在假的校園地圖上隨機挑 pairs 組起點和終點，記錄三種找路方法平均花幾毫秒、展開幾個點。

    線性版 Dijkstra 在某個規模累計超過 list_limit 秒就停，更大的規模都標「太久」。
    """
    rows = []
    list_too_long = False
    for args in sizes:
        g = make_campus(*args, seed=1)
        rng = random.Random(len(g))
        nodes = g.nodes()
        qs = [(rng.choice(nodes), rng.choice(nodes)) for _ in range(pairs)]
        row = [len(g)]
        for name, f in FINDERS.items():
            if name == "Dijkstra(list)" and list_too_long:
                row += [TOO_LONG, TOO_LONG]
                continue
            t0 = time.perf_counter()
            exp, done = 0, 0
            for s, t in qs:
                exp += f.find(g, s, t).expanded
                done += 1
                if name == "Dijkstra(list)" and time.perf_counter() - t0 > list_limit:
                    list_too_long = True
                    break
            if done < pairs:
                row += [TOO_LONG, TOO_LONG]
            else:
                row += [round((time.perf_counter() - t0) * 1000 / pairs, 3), round(exp / pairs, 1)]
        rows.append(row)
    _write("paths.csv", ["V", "heap_ms", "heap_expanded", "list_ms", "list_expanded",
                         "astar_ms", "astar_expanded"], rows)
    return rows


def bench_tsp(ks, brute_limit=10.0):
    """用 k 個中間地點的隨機距離表，記錄三種方法各花幾毫秒，以及貪婪法比最短多走幾 %。暴力法超過 brute_limit 秒就標「太久」。"""
    rows = []
    for k in ks:
        m = make_matrix(k, seed=k)
        row = [k]
        res = {}
        for o in (BruteForce(brute_limit), Greedy(), HeldKarp()):
            t0 = time.perf_counter()
            r = o.solve(m)
            res[o.name] = r
            row.append(TOO_LONG if r.timed_out else round((time.perf_counter() - t0) * 1000, 3))
        best = res["Held-Karp"].cost
        row.append(round((res["貪婪法"].cost - best) / best * 100, 2))
        rows.append(row)
    _write("tsp.csv", ["k", "brute_ms", "greedy_ms", "heldkarp_ms", "greedy_gap_pct"], rows)
    return rows


def plot(slot_rows, path_rows, tsp_rows):
    """有裝 matplotlib 就畫三張圖，沒裝就跳過並提示。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("沒有 matplotlib，只寫 CSV；要畫圖請 pip install matplotlib")
        return

    # 和程式畫面用同一套顏色：好的方法用藍色，慢的用灰色，第三種用綠色
    colors = {"binary search": "#1f4e79", "linear scan": "#8a96a3",
              "Dijkstra + heap": "#1f4e79", "Dijkstra + list": "#8a96a3", "A*": "#2f8f5b",
              "brute force": "#8a96a3", "greedy": "#2f8f5b", "Held-Karp": "#1f4e79"}

    def line(ax, xs, ys, label):
        pts = [(x, y) for x, y in zip(xs, ys) if y != TOO_LONG]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=label,
                color=colors[label], linewidth=2.2, markersize=6)

    def save(fig, ax, name, xlabel, ylabel):
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel(xlabel, fontsize=14)
        ax.set_ylabel(ylabel, fontsize=14)
        ax.legend(fontsize=12, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(True, which="major", color="#e3e6e0", linewidth=0.8)
        ax.set_axisbelow(True)
        fig.tight_layout()
        fig.savefig(RESULTS / name, dpi=150)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    xs = [r[0] for r in slot_rows]
    line(ax, xs, [r[1] for r in slot_rows], "binary search")
    line(ax, xs, [r[2] for r in slot_rows], "linear scan")
    save(fig, ax, "slots.png", "slots per room (k)", "ms / 1000 queries")

    fig, ax = plt.subplots(figsize=(8, 5))
    xs = [r[0] for r in path_rows]
    for i, label in ((1, "Dijkstra + heap"), (3, "Dijkstra + list"), (5, "A*")):
        line(ax, xs, [r[i] for r in path_rows], label)
    save(fig, ax, "paths.png", "nodes (V)", "ms per query")

    fig, ax = plt.subplots(figsize=(8, 5))
    xs = [r[0] for r in tsp_rows]
    for i, label in ((1, "brute force"), (2, "greedy"), (3, "Held-Karp")):
        line(ax, xs, [r[i] for r in tsp_rows], label)
    ax.set_xscale("linear")
    save(fig, ax, "tsp.png", "stops (k)", "ms")


def main(argv):
    """跑三組實驗，存成 CSV，再畫圖。"""
    if "--quick" in argv:
        s = bench_slots((10, 100), queries=50)
        p = bench_paths(((1, 2, 3), (2, 3, 5)), pairs=3, list_limit=5)
        t = bench_tsp(range(2, 6), brute_limit=2)
    else:
        s = bench_slots((10, 100, 1000, 10000))
        # 大約 100、1,000、5,000、20,000 個點
        p = bench_paths(((1, 4, 12), (4, 5, 24), (8, 8, 39), (16, 10, 62)))
        t = bench_tsp(range(4, 12))
    for name, rows in (("時段查詢", s), ("找路", p), ("TSP", t)):
        print(name)
        for r in rows:
            print("  ", r)
    plot(s, p, t)
    print(f"結果在 {RESULTS.name}/")


if __name__ == "__main__":
    main(sys.argv[1:])
