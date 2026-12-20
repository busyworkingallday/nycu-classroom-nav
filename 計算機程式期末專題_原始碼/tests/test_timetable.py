import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import random
import unittest

from src.models import overlaps, Room, Timetable, P
from src.synthetic import make_slots


def tt_with(*slots):
    tt = Timetable()
    for s in slots:
        tt.add(*s)
    tt.freeze()
    return tt


class TestTimetable(unittest.TestCase):
    def test_overlapping_merged(self):
        tt = tt_with(("R", 1, 2, 5), ("R", 1, 4, 6))
        self.assertEqual(tt.slots("R"), [(2, 6)])

    def test_contained_slot_merged(self):
        tt = tt_with(("R", 1, 2, 10), ("R", 1, 3, 4))
        self.assertEqual(tt.slots("R"), [(2, 10)])
        self.assertFalse(tt.is_free("R", 1, 6, 1))

    def test_add_bounds(self):
        for args in ((1, 0, P), (0, 0, 0), (8, 0, 0), (1, -1, 0)):
            with self.assertRaises(ValueError, msg=str(args)):
                Timetable().add("R", *args)

    def test_adjacent_not_merged_and_days_separate(self):
        tt = tt_with(("R", 1, 2, 3), ("R", 1, 4, 5), ("R", 1, P - 1, P - 1), ("R", 2, 0, 0))
        self.assertEqual(tt.slots("R"), [(2, 3), (4, 5), (P - 1, P - 1), (P, P)])
        self.assertTrue(tt.is_free("R", 1, 6, 1))
        self.assertFalse(tt.is_free("R", 1, 3, 2))
        self.assertTrue(tt.is_free("R", 2, 1, 3))
        self.assertFalse(tt.is_free("R", 2, 0, 1))

    def test_free_until(self):
        tt = tt_with(("R", 1, 4, 5), ("R", 1, 8, 9), ("R", 2, 0, 0))
        self.assertEqual(tt.free_until("R", 1, 0), 4)
        self.assertEqual(tt.free_until("R", 1, 6), 8)
        self.assertEqual(tt.free_until("R", 1, 10), P)   # 今天之後都沒課；隔天第 0 節有課不算
        self.assertEqual(tt.free_until("R", 1, 4), 4)    # 正在上課的話，可以用到的節次就是現在這一節，等於沒空
        self.assertEqual(tt.free_until("X", 3, 2), P)

    def test_current_period(self):
        from datetime import datetime
        from src.models import current_period, PERIODS
        mon = datetime(2026, 12, 14, 8, 30)      # 星期一上課中
        self.assertEqual(current_period(mon), (1, PERIODS.index("1")))
        self.assertEqual(current_period(mon.replace(hour=10, minute=5)), (1, PERIODS.index("3")))  # 下課算下一節
        self.assertIsNone(current_period(mon.replace(hour=23)))

    def test_room_without_classes_is_free(self):
        tt = tt_with()
        self.assertTrue(tt.is_free("X", 3, 0, P))

    def test_out_of_range(self):
        tt = tt_with(("R", 1, 0, 0))
        for args in ((1, P - 1, 2), (1, 0, 0), (8, 0, 1), (0, 0, 1), (1, -1, 1)):
            with self.assertRaises(ValueError):
                tt.is_free("R", *args)
        with self.assertRaises(ValueError):
            tt.free_rooms([], 1, P - 1, 2, 1)  # 沒有教室也要報超出範圍
        with self.assertRaises(ValueError):
            Timetable().add("R", 1, 3, 2)

    def test_free_rooms_filters(self):
        rooms = [Room("A1", "A", 1, 30, "n1"), Room("A2", "A", 1, 80, "n2"), Room("B1", "B", 1, 80, "n3")]
        tt = tt_with(("A2", 1, 2, 3))
        ids = lambda rs: [r.room_id for r in rs]
        self.assertEqual(ids(tt.free_rooms(rooms, 1, 2, 1, 10)), ["A1", "B1"])
        self.assertEqual(ids(tt.free_rooms(rooms, 1, 2, 1, 50)), ["B1"])
        self.assertEqual(ids(tt.free_rooms(rooms, 1, 2, 1, 30)), ["A1", "B1"])  # 容量剛好等於人數也算
        self.assertEqual(ids(tt.free_rooms(rooms, 1, 4, 1, 50, building="A")), ["A2"])

    def test_binary_equals_linear(self):
        rng = random.Random(3)
        for k in (0, 1, 10, 200):
            slots = make_slots(k, seed=k)
            hi = slots[-1][1] + 3 if slots else 5
            for _ in range(300):
                s = rng.randint(0, hi)
                e = s + rng.randint(0, 3)
                self.assertEqual(overlaps(slots, s, e, "binary"), overlaps(slots, s, e, "linear"))


if __name__ == "__main__":
    unittest.main()
