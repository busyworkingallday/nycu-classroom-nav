"""自己寫的 Stack、Queue、MinHeap，沿用塔防專題的版本。"""


class _Node:
    """Stack 用的鏈結串列節點。"""

    __slots__ = ("item", "next")

    def __init__(self, item, next_node):
        self.item = item
        self.next = next_node


class Stack:
    """用鏈結串列寫的 Stack，後進先出。"""

    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, item):
        """把 item 放到頂端。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        self._top = _Node(item, self._top)
        self._size += 1

    def pop(self):
        """拿出頂端的元素。Stack 是空的就丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._top is None:
            raise IndexError("pop from empty Stack")
        node = self._top
        self._top = node.next
        self._size -= 1
        return node.item

    def peek(self):
        """看頂端的元素，但不拿出來。Stack 是空的就丟 IndexError。"""
        if self._top is None:
            raise IndexError("peek from empty Stack")
        return self._top.item

    def is_empty(self):
        return self._top is None

    def clear(self):
        """清空 Stack。"""
        self._top = None
        self._size = 0

    def __len__(self):
        return self._size


class Queue:
    """用環狀陣列寫的 Queue，先進先出。一開始可以放 8 個，滿了會自動加倍。"""

    def __init__(self):
        """建立空的 Queue，初始容量 8。"""
        self._data = [None] * 8
        self._head = 0
        self._size = 0

    def _grow(self):
        """把容量加倍。從 head 開始依序搬到新陣列，繞回開頭的元素也會接在正確的位置。

        時間複雜度：O(n)
        空間複雜度：O(n)
        """
        old = self._data
        cap = len(old)
        new = [None] * (cap * 2)
        for i in range(self._size):
            new[i] = old[(self._head + i) % cap]
        self._data = new
        self._head = 0

    def enqueue(self, item):
        """把 item 排到最後面，陣列滿了就先加倍。

        時間複雜度：攤銷 O(1)，擴充那一次為 O(n)
        空間複雜度：攤銷 O(1)
        """
        if self._size == len(self._data):
            self._grow()
        self._data[(self._head + self._size) % len(self._data)] = item
        self._size += 1

    def dequeue(self):
        """拿出最前面的元素。Queue 是空的就丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._size == 0:
            raise IndexError("dequeue from empty Queue")
        item = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return item

    def peek(self):
        """看最前面的元素，但不拿出來。Queue 是空的就丟 IndexError。"""
        if self._size == 0:
            raise IndexError("peek from empty Queue")
        return self._data[self._head]

    def is_empty(self):
        return self._size == 0

    def __len__(self):
        return self._size


class MinHeap:
    """用陣列寫的最小堆積，每筆存 (key, item)，只比較 key。"""

    def __init__(self, pairs=None):
        """建立最小堆積。有給 pairs 的話，先複製一份，再由下往上整理成堆積，不會動到傳進來的資料。

        時間複雜度：O(n)，沒給 pairs 時是 O(1)
        空間複雜度：O(n)（複製一份）
        """
        self._a = [(k, v) for k, v in pairs] if pairs is not None else []
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)

    def _sift_up(self, i):
        """把位置 i 的元素往上移，直到它不比父節點小。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        x = a[i]
        while i > 0:
            p = (i - 1) // 2
            if x[0] < a[p][0]:
                a[i] = a[p]
                i = p
            else:
                break
        a[i] = x

    def _sift_down(self, i):
        """把位置 i 的元素往下移，直到它不比子節點大。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        n = len(a)
        x = a[i]
        while True:
            c = 2 * i + 1
            if c >= n:
                break
            if c + 1 < n and a[c + 1][0] < a[c][0]:
                c += 1
            if a[c][0] < x[0]:
                a[i] = a[c]
                i = c
            else:
                break
        a[i] = x

    def push(self, key, item):
        """放進一筆 (key, item)。

        時間複雜度：O(log n)
        空間複雜度：O(1)（陣列攤銷擴充）
        """
        self._a.append((key, item))
        self._sift_up(len(self._a) - 1)

    def pop(self):
        """拿出 key 最小的那筆。堆積是空的就丟 IndexError。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        if not a:
            raise IndexError("pop from empty MinHeap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top

    def peek(self):
        """看 key 最小的那筆，但不拿出來。堆積是空的就丟 IndexError。"""
        if not self._a:
            raise IndexError("peek from empty MinHeap")
        return self._a[0]

    def is_empty(self):
        return not self._a

    def __len__(self):
        return len(self._a)


