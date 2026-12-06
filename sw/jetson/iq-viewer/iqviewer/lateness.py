"""실시간보다 늦은 정도(작업 261205 FR-21)를 칸으로 센다. 화면과 무관하고 numpy를 쓰지 않는다.

늦음 = 받은 시각 - (기준 시각 + first_sample / fs_hz). 값을 다 저장하지 않는다(30분이면 수천만 개).
-100 ms-1초는 0.1 ms 간격, 1-60초는 10 ms 간격의 칸으로 세고, 그 밖은 따로 센다.
최댓값은 정확한 값을 둔다. 중앙값과 95번째 백분위수는 그 값이 든 칸의 위 끝 값이다(조금 크게 나옴).
"""
import math

LOW_S = -0.1             # 이보다 작으면 below
FINE_TOP_S = 1.0         # 여기까지 0.1 ms 칸
FINE_PER_S = 10000       # 1초에 칸 10,000개(0.1 ms)
COARSE_TOP_S = 60.0      # 여기까지 10 ms 칸, 그 이상은 above
COARSE_PER_S = 100       # 1초에 칸 100개(10 ms)
FINE_BINS = int(round((FINE_TOP_S - LOW_S) * FINE_PER_S))            # 11,000
COARSE_BINS = int(round((COARSE_TOP_S - FINE_TOP_S) * COARSE_PER_S))  # 5,900
WINDOW_S = 1.0           # 화면과 상태 줄에 보이는 "최근 1초 최댓값"의 구간


class Lateness(object):
    """늦은 정도를 센다. 한 스레드(수신 스레드)가 add()를 부르고, 읽는 쪽은 잠금으로 막는다(부르는 쪽 일)."""

    def __init__(self):
        self.bins = [0] * (FINE_BINS + COARSE_BINS)
        self.count = 0
        self.below = 0           # LOW_S보다 작음
        self.above = 0           # COARSE_TOP_S 이상
        self.max_s = None
        self._win_start = None   # 지금 1초 구간이 시작된 시각
        self._win_max = None     # 지금 구간의 최댓값
        self._last_max = None    # 바로 앞에 끝난 구간의 최댓값

    @staticmethod
    def index(value_s):
        """값이 들어갈 칸 번호. 범위 밖이면 None."""
        if value_s < LOW_S or value_s >= COARSE_TOP_S:
            return None
        if value_s < FINE_TOP_S:
            return min(int(math.floor((value_s - LOW_S) * FINE_PER_S)), FINE_BINS - 1)
        return FINE_BINS + min(int(math.floor((value_s - FINE_TOP_S) * COARSE_PER_S)), COARSE_BINS - 1)

    @staticmethod
    def upper_edge(index):
        """칸의 위 끝 값(초)."""
        if index < FINE_BINS:
            return LOW_S + (index + 1) / float(FINE_PER_S)
        return FINE_TOP_S + (index - FINE_BINS + 1) / float(COARSE_PER_S)

    def add(self, value_s, now):
        """값 하나를 센다. now는 받은 시각(time.monotonic)으로 1초 구간을 나누는 데 쓴다."""
        self.count += 1
        if self.max_s is None or value_s > self.max_s:
            self.max_s = value_s
        i = self.index(value_s)
        if i is not None:
            self.bins[i] += 1
        elif value_s < LOW_S:
            self.below += 1
        else:
            self.above += 1
        if self._win_start is None:
            self._win_start, self._win_max = now, value_s
        elif now - self._win_start >= WINDOW_S:
            self._last_max = self._win_max
            self._win_start, self._win_max = now, value_s
        elif value_s > self._win_max:
            self._win_max = value_s

    def recent_max(self):
        """최근 1초 구간의 최댓값(초). 끝난 구간이 아직 없으면 지금 구간의 값, 값이 없으면 None."""
        return self._last_max if self._last_max is not None else self._win_max

    def copy_counts(self):
        """요약을 계산할 재료의 복사본. 잠근 채 부르고 계산은 잠금 밖에서 한다."""
        return list(self.bins), self.count, self.below, self.above, self.max_s


def percentile(counts, q):
    """copy_counts()의 결과에서 q 백분위수(초, 가장 가까운 순위). 값이 없으면 None.

    below에 든 순위면 LOW_S, above에 든 순위면 max_s를 돌려준다(둘 다 그 값들의 위 끝).
    """
    bins, count, below, above, max_s = counts
    if count == 0:
        return None
    rank = max(1, int(math.ceil(q / 100.0 * count)))
    if rank <= below:
        return LOW_S
    seen = below
    for i, n in enumerate(bins):
        if n:
            seen += n
            if seen >= rank:
                return min(Lateness.upper_edge(i), max_s)
    return max_s


def summary(counts):
    """끝날 때의 요약(ms). 값이 없으면 중앙값 등은 None."""
    _bins, count, below, above, max_s = counts

    def ms(value):
        return None if value is None else round(value * 1000.0, 1)

    return {"late_count": count, "late_median_ms": ms(percentile(counts, 50)),
            "late_p95_ms": ms(percentile(counts, 95)), "late_max_ms": ms(max_s),
            "late_below": below, "late_above": above}
