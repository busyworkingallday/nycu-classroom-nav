"""資料模型：節次、大樓、教室，以及判斷教室有沒有空的 Timetable。"""
from .sorting import merge_sort, lower_bound, linear_first

# 節次代碼和上課時間，2026-12-14 和交大課程時間表網站核對過
PERIODS = ("y", "z", "1", "2", "3", "4", "n", "5", "6", "7", "8", "9", "a", "b", "c", "d")
PERIOD_TIMES = (("06:00", "06:50"), ("07:00", "07:50"), ("08:00", "08:50"), ("09:00", "09:50"),
                ("10:10", "11:00"), ("11:10", "12:00"), ("12:20", "13:10"), ("13:20", "14:10"),
                ("14:20", "15:10"), ("15:30", "16:20"), ("16:30", "17:20"), ("17:30", "18:20"),
                ("18:30", "19:20"), ("19:30", "20:20"), ("20:30", "21:20"), ("21:30", "22:20"))
P = len(PERIODS)


def current_period(now):
    """把現在的時間換成 (星期幾, 第幾節)。上課中就算這一節，下課時間算下一節；最後一節結束後回傳 None。"""
    hm = now.strftime("%H:%M")
    for i, (_, end) in enumerate(PERIOD_TIMES):
        if hm < end:
            return now.isoweekday(), i
    return None


def overlaps(slots, s, e, method="binary"):
    """判斷 [s, e] 有沒有和 slots 裡任何一段重疊。slots 要依開始時間排好、互不重疊，頭尾都算在區間內。

    做法是用 binary search 找第一個結束時間 >= s 的區間，再看它的開始時間是不是 <= e。
    時間複雜度：binary O(log k)；linear O(k)（k = 區間數）
    空間複雜度：binary O(1)；linear O(1)
    """
    end_of = lambda slot: slot[1]
    if method == "binary":
        i = lower_bound(slots, s, end_of)
    elif method == "linear":
        i = linear_first(slots, s, end_of)
    else:
        raise ValueError(f"不認得的 method：{method}")
    return i < len(slots) and slots[i][0] <= e


class Building:
    """一棟大樓，記錄代碼、中文館名、樓層數、教室清單，以及地圖樓層和現場樓層差幾層。"""

    def __init__(self, name, floors, floor_offset=0, label=None):
        """建立一棟大樓，一開始沒有教室。label 是中文館名，沒給就用代碼。"""
        self.__name = name
        self.__label = label or name
        self.__floors = floors
        self.__floor_offset = floor_offset
        self.__rooms = []

    @property
    def name(self):
        return self.__name

    @property
    def label(self):
        return self.__label

    @property
    def floors(self):
        return self.__floors

    @property
    def floor_offset(self):
        """地圖樓層減掉現場樓層。"""
        return self.__floor_offset

    @property
    def rooms(self):
        """回傳教室清單的複本。"""
        return list(self.__rooms)

    def add_room(self, room):
        """把一間教室加進這棟大樓。"""
        self.__rooms.append(room)

    def local_floor(self, floor):
        """把地圖樓層換成現場看到的樓層，顯示用。"""
        return floor - self.__floor_offset


class Room:
    """一間教室。建立之後屬性只能讀，不能改。"""

    def __init__(self, room_id, building, floor, capacity, node_id, capacity_estimated=False):
        self.__room_id = room_id
        self.__building = building
        self.__floor = floor
        self.__capacity = capacity
        self.__capacity_estimated = capacity_estimated
        self.__node_id = node_id

    @property
    def room_id(self):
        return self.__room_id

    @property
    def building(self):
        return self.__building

    @property
    def floor(self):
        return self.__floor

    @property
    def capacity(self):
        return self.__capacity

    @property
    def capacity_estimated(self):
        """容量是不是估計值。"""
        return self.__capacity_estimated

    @property
    def node_id(self):
        """這間教室在地圖上對應的點。"""
        return self.__node_id

    def __repr__(self):
        return f"Room({self.__room_id})"


class Timetable:
    """記錄每間教室什麼時候有課。星期和節次合成一個整數 t = (星期 - 1) × P + 節次索引，每堂課就是 t 軸上的一個區間。"""

    def __init__(self, periods=P):
        """建立空的課表。periods 是一天有幾節，測試用的合成資料可以改。"""
        self._p = periods
        self._slots = {}
        self._frozen = False

    def add(self, room_id, day, start, end):
        """加入一堂課佔用的時段。start、end 是節次索引，頭尾都算；不合法就丟 ValueError。"""
        if self._frozen:
            raise ValueError("freeze() 之後不能再 add")
        if not 1 <= day <= 7:
            raise ValueError(f"day 要在 1-7：{day}")
        if not 0 <= start <= end < self._p:
            raise ValueError(f"節次不合法：{start}-{end}")
        base = (day - 1) * self._p
        self._slots.setdefault(room_id, []).append((base + start, base + end))

    def freeze(self):
        """資料讀完後呼叫：把每間教室的區間依開始時間排好，重疊的合併（例如合堂課）。只是前後相連的不合併。

        時間複雜度：O(N log k)（N = 全部時段數，k = 單間最多時段數）
        空間複雜度：O(N)
        """
        for room_id, slots in self._slots.items():
            merged = []
            for s, e in merge_sort(slots, key=lambda x: x[0]):
                if merged and s <= merged[-1][1]:
                    if e > merged[-1][1]:
                        merged[-1] = (merged[-1][0], e)
                else:
                    merged.append((s, e))
            self._slots[room_id] = merged
        self._frozen = True

    def slots(self, room_id):
        """回傳某間教室排好的區間（複本）。"""
        return list(self._slots.get(room_id, []))

    def _span(self, day, start, length):
        """把查詢條件換成 t 軸上的區間 (s, e)，條件不合法就丟 ValueError。"""
        if not self._frozen:
            raise ValueError("要先 freeze()")
        if not 1 <= day <= 7:
            raise ValueError(f"day 要在 1-7：{day}")
        if length < 1 or start < 0 or start + length - 1 >= self._p:
            raise ValueError("超出範圍")
        s = (day - 1) * self._p + start
        return s, s + length - 1

    def is_free(self, room_id, day, start, length, method="binary"):
        """某天從第 start 節起連續 length 節，這間教室是不是都沒課。超出範圍就丟 ValueError。

        時間複雜度：binary O(log k)；linear O(k)
        空間複雜度：O(1)
        """
        s, e = self._span(day, start, length)
        return not overlaps(self._slots.get(room_id, []), s, e, method)

    def free_until(self, room_id, day, start):
        """從第 start 節起，這間教室可以用到哪一節。回傳當天下一堂課開始的節次索引，之後都沒課就回傳 P。

        一樣用 binary search 找第一個結束時間 >= start 的區間，再看它是不是同一天。
        時間複雜度：O(log k)
        空間複雜度：O(1)
        """
        s, _ = self._span(day, start, 1)
        slots = self._slots.get(room_id, [])
        i = lower_bound(slots, s, lambda slot: slot[1])
        day_end = day * self._p - 1
        if i < len(slots) and slots[i][0] <= day_end:
            return slots[i][0] - (day - 1) * self._p if slots[i][0] > s else start
        return self._p

    def free_rooms(self, rooms, day, start, length, people, building=None):
        """篩出容量夠、在指定大樓（可以不限）、那段時間又沒課的教室，順序和 rooms 一樣。

        時間複雜度：O(R log k)
        空間複雜度：O(R)
        """
        s, e = self._span(day, start, length)
        return [r for r in rooms
                if r.capacity >= people
                and (building is None or r.building == building)
                and not overlaps(self._slots.get(r.room_id, []), s, e)]
