"""排序和搜尋：merge sort（沿用塔防專題）、迴圈版和遞迴版的 binary search，以及拿來比較用的線性搜尋。"""


def merge_sort(items, key=None, reverse=False):
    """merge sort，回傳排好的新 list，不改原本的 list。排序是穩定的。

    reverse=True 時由大到小排，一樣大的元素仍保持原本的先後。
    時間複雜度：O(n log n)，最好和最差都一樣
    空間複雜度：O(n)，另外遞迴要 O(log n)
    """
    kf = key if key is not None else (lambda x: x)
    pairs = [(kf(x), x) for x in items]

    # 一樣大的時候先拿左邊的，排序才會穩定。
    if reverse:
        right_first = lambda a, b: b[0] > a[0]
    else:
        right_first = lambda a, b: b[0] < a[0]

    def sort(lst):
        if len(lst) <= 1:
            return lst
        mid = len(lst) // 2
        left, right = sort(lst[:mid]), sort(lst[mid:])
        out = []
        i = j = 0
        while i < len(left) and j < len(right):
            if right_first(left[i], right[j]):
                out.append(right[j])
                j += 1
            else:
                out.append(left[i])
                i += 1
        out.extend(left[i:])
        out.extend(right[j:])
        return out

    return [p[1] for p in sort(pairs)]


def lower_bound(seq, target, key):
    """迴圈版 binary search：找第一個 key(seq[i]) >= target 的位置，全部都比較小就回傳 len(seq)。

    seq 要先依 key 由小到大排好。
    時間複雜度：O(log n)
    空間複雜度：O(1)
    """
    lo, hi = 0, len(seq)
    while lo < hi:
        mid = (lo + hi) // 2
        if key(seq[mid]) < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


def lower_bound_rec(seq, target, key, lo=0, hi=None):
    """遞迴版的 binary search，結果和 lower_bound 一樣。

    時間複雜度：O(log n)
    空間複雜度：O(log n)，遞迴的深度
    """
    if hi is None:
        hi = len(seq)
    if lo >= hi:
        return lo
    mid = (lo + hi) // 2
    if key(seq[mid]) < target:
        return lower_bound_rec(seq, target, key, mid + 1, hi)
    return lower_bound_rec(seq, target, key, lo, mid)


def linear_first(seq, target, key):
    """線性搜尋，拿來和 binary search 比速度：從頭一個一個看，找第一個 key(seq[i]) >= target 的位置，找不到就回傳 len(seq)。

    時間複雜度：O(n)
    空間複雜度：O(1)
    """
    for i in range(len(seq)):
        if key(seq[i]) >= target:
            return i
    return len(seq)
