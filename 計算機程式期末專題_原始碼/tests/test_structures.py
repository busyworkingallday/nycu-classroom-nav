import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import random
import unittest

from src.structures import Stack, Queue, MinHeap


class Opaque:
    """沒有 __lt__ 的物件，用來確認 MinHeap 不會比較 item。"""

    def __init__(self, tag):
        self.tag = tag


class TestStack(unittest.TestCase):
    def test_empty_raises(self):
        s = Stack()
        self.assertTrue(s.is_empty())
        self.assertEqual(len(s), 0)
        with self.assertRaises(IndexError):
            s.pop()
        with self.assertRaises(IndexError):
            s.peek()

    def test_lifo(self):
        s = Stack()
        for i in range(5):
            s.push(i)
        self.assertEqual(len(s), 5)
        self.assertEqual(s.peek(), 4)
        self.assertEqual(len(s), 5)
        self.assertEqual([s.pop() for _ in range(5)], [4, 3, 2, 1, 0])
        self.assertTrue(s.is_empty())

    def test_clear(self):
        s = Stack()
        s.push(1)
        s.push(2)
        s.clear()
        self.assertTrue(s.is_empty())
        self.assertEqual(len(s), 0)
        with self.assertRaises(IndexError):
            s.pop()
        s.push(9)
        self.assertEqual(s.pop(), 9)


class TestQueue(unittest.TestCase):
    def test_empty_raises(self):
        q = Queue()
        self.assertTrue(q.is_empty())
        with self.assertRaises(IndexError):
            q.dequeue()
        with self.assertRaises(IndexError):
            q.peek()

    def test_fifo(self):
        q = Queue()
        for i in range(5):
            q.enqueue(i)
        self.assertEqual(len(q), 5)
        self.assertEqual(q.peek(), 0)
        self.assertEqual([q.dequeue() for _ in range(5)], [0, 1, 2, 3, 4])
        self.assertTrue(q.is_empty())

    def test_grow_many(self):
        q = Queue()
        for i in range(1000):
            q.enqueue(i)
        self.assertEqual([q.dequeue() for _ in range(1000)], list(range(1000)))

    def test_grow_after_wraparound(self):
        q = Queue()
        for i in range(6):
            q.enqueue(i)
        for _ in range(5):
            q.dequeue()          # head 前進到 5
        for i in range(6, 13):   # 一直加到繞回開頭，加第 9 個時會擴充
            q.enqueue(i)
        self.assertEqual(len(q), 8)
        q.enqueue(13)            # 這時 head 在陣列中間，tail 已經繞回開頭，而且陣列滿了
        self.assertEqual([q.dequeue() for _ in range(len(q))], list(range(5, 14)))

    def test_random_against_list(self):
        rng = random.Random(7)
        q, ref, n = Queue(), [], 0
        for _ in range(5000):
            if ref and rng.random() < 0.45:
                self.assertEqual(q.dequeue(), ref.pop(0))
            else:
                q.enqueue(n)
                ref.append(n)
                n += 1
            self.assertEqual(len(q), len(ref))
            if ref:
                self.assertEqual(q.peek(), ref[0])


class TestMinHeap(unittest.TestCase):
    def test_empty_raises(self):
        h = MinHeap()
        self.assertTrue(h.is_empty())
        self.assertEqual(len(h), 0)
        with self.assertRaises(IndexError):
            h.pop()
        with self.assertRaises(IndexError):
            h.peek()

    def test_push_pop_peek(self):
        h = MinHeap()
        for k in (5, 3, 8, 1):
            h.push(k, "v%d" % k)
        self.assertEqual(h.peek(), (1, "v1"))
        self.assertEqual(len(h), 4)
        self.assertEqual(h.pop(), (1, "v1"))
        self.assertEqual(h.pop(), (3, "v3"))
        self.assertFalse(h.is_empty())

    def test_random_vs_sorted(self):
        rng = random.Random(12345)
        keys = [rng.randint(-1000, 1000) for _ in range(500)]
        h = MinHeap()
        for k in keys:
            h.push(k, None)
        self.assertEqual([h.pop()[0] for _ in range(len(keys))], sorted(keys))

    def test_float_and_tuple_keys(self):
        rng = random.Random(99)
        fk = [rng.random() for _ in range(200)]
        h = MinHeap([(k, i) for i, k in enumerate(fk)])
        self.assertEqual([h.pop()[0] for _ in fk], sorted(fk))
        tk = [(rng.randint(0, 5), rng.randint(0, 5)) for _ in range(200)]
        h = MinHeap()
        for k in tk:
            h.push(k, None)
        self.assertEqual([h.pop()[0] for _ in tk], sorted(tk))

    def test_heapify_equals_push(self):
        rng = random.Random(2024)
        for n in (0, 1, 2, 3, 10, 257):
            pairs = [(rng.randint(0, 50), i) for i in range(n)]
            a = MinHeap(pairs)
            b = MinHeap()
            for k, v in pairs:
                b.push(k, v)
            self.assertEqual(len(a), n)
            ka = [a.pop()[0] for _ in range(n)]
            kb = [b.pop()[0] for _ in range(n)]
            self.assertEqual(ka, kb)
            self.assertEqual(ka, sorted(k for k, _ in pairs))

    def test_does_not_mutate_input(self):
        pairs = [(5, "a"), (1, "b"), (3, "c"), (2, "d")]
        copy = list(pairs)
        h = MinHeap(pairs)
        h.pop()
        h.push(0, "z")
        self.assertEqual(pairs, copy)

    def test_accepts_iterable(self):
        h = MinHeap((k, k) for k in (3, 1, 2))
        self.assertEqual(h.pop(), (1, 1))

    def test_incomparable_items_with_duplicate_keys(self):
        items = [Opaque(i) for i in range(50)]
        h = MinHeap()
        for i, o in enumerate(items):
            h.push(i % 3, o)
        h2 = MinHeap([(i % 3, {"i": i}) for i in range(50)])
        out = [h.pop() for _ in range(50)]
        self.assertEqual([k for k, _ in out], sorted(i % 3 for i in range(50)))
        self.assertEqual(set(id(o) for _, o in out), set(id(o) for o in items))
        self.assertEqual([h2.pop()[0] for _ in range(50)], sorted(i % 3 for i in range(50)))


