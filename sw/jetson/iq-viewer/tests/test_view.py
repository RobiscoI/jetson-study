"""화면과 무관한 표시 로직(view.py)과 실행 옵션(__main__.parse_args) 시험. PyQt5 없이 돈다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
심볼 계산은 MATLAB 신호원으로 만든 시험 벡터 sw/shared/test-vectors/sg-signals/를 쓴다.
"""
import contextlib
import io
import itertools
import json
import math
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import __main__ as cli  # noqa: E402
from iqviewer import client as icd  # noqa: E402
from iqviewer import dsp  # noqa: E402
from iqviewer import view  # noqa: E402

FS = 1000000
FULL = 32767.0
VECTOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "shared",
                          "test-vectors", "sg-signals")
CONFIG_1M = dict(fc_hz=915000000, fs_hz=1000000, bw_hz=1000000, ch_mask=1, gain_mode=0, gain_db=0,
                 pkt_samples=4096)


def load_vector(name):
    """시험 벡터 -> (iq int16 (n, 2), 설정 dict). 형식은 벡터 폴더의 README.md."""
    with open(os.path.join(VECTOR_DIR, name + ".json"), encoding="utf-8") as f:
        meta = json.load(f)
    iq = np.fromfile(os.path.join(VECTOR_DIR, meta["iq_file"]), dtype="<i2").reshape(-1, 2)
    return iq, meta


def tone(freq_hz, level_dbfs, count, fs=FS):
    n = np.arange(count)
    amp = FULL * 10.0 ** (level_dbfs / 20.0)
    phase = 2.0 * np.pi * freq_hz * n / fs
    return np.stack((np.round(amp * np.cos(phase)), np.round(amp * np.sin(phase))), axis=1).astype(np.int16)


class FakeClient(object):
    """snapshot()만 흉내 낸다. 요청받은 샘플 수를 기록한다.

    end_index: 마지막 샘플 다음의 스트림 안 번호(가지고 있는 샘플의 첫 번호 = end_index - 샘플 수).
    """

    def __init__(self, iq, end_index=1000, contiguous=True, stream=1):
        self.iq, self.end_index, self.contiguous, self.stream = iq, end_index, contiguous, stream
        self.requests = []

    def snapshot(self, count, channel=0):
        self.requests.append((count, channel))
        iq = self.iq[self.iq.shape[0] - min(count, self.iq.shape[0]):]
        return iq, self.end_index - iq.shape[0], self.contiguous, self.stream


class Spy(object):
    def __init__(self, name, needed):
        self.name, self.calls, self.sizes = name, 0, []
        self.spec = view.GraphSpec(name, lambda st: needed, self.compute)

    def compute(self, iq, _settings, _tick):
        self.calls += 1
        self.sizes.append(iq.shape[0])
        return self.name


class GraphSetTest(unittest.TestCase):
    def test_disabled_graph_is_not_computed(self):
        # FR-38: 끈 그래프의 계산 함수는 불리지 않고, 다시 켜면 다음 tick()에서 불린다.
        a, b = Spy("a", 100), Spy("b", 5000)
        st = view.ViewSettings(nfft=256, navg=2)              # 측정값 구간 512
        graphs = view.GraphSet(st, specs=[a.spec, b.spec])
        client = FakeClient(tone(1000, -10, 8000))
        results = graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (1, 1))
        self.assertEqual((results["a"], results["b"]), ("a", "b"))
        self.assertEqual(client.requests[-1][0], 5000)        # 켜진 그래프가 필요한 수의 최댓값
        graphs.set_enabled("b", False)
        results = graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (2, 1))
        self.assertNotIn("b", results)
        self.assertEqual(client.requests[-1][0], 512)         # 측정값 구간이 남는다
        self.assertEqual(a.sizes[-1], 100)
        graphs.set_enabled("b", True)
        graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (3, 2))
        self.assertEqual(len(client.requests), 3)             # tick() 한 번에 스냅숏 한 번
        self.assertEqual(graphs.last_snapshot, (1000 - 5000, True, 1, 5000))

    def test_all_off_still_measures_power(self):
        graphs = view.GraphSet(view.ViewSettings(nfft=1024, navg=4), enabled=[])
        results = graphs.tick(FakeClient(tone(1000, -10, 8192)))
        self.assertEqual(sorted(results), ["power"])
        self.assertAlmostEqual(results["power"], -10.0, delta=0.01)

    def test_unknown_graph(self):
        with self.assertRaises(ValueError):
            view.GraphSet(enabled=["spectrogram"])
        with self.assertRaises(ValueError):
            view.GraphSet().set_enabled("eyes", True)
        with self.assertRaises(ValueError):                    # 등록하지 않은 그래프
            view.GraphSet(specs=[Spy("a", 1).spec], enabled=[view.EYE])

    def test_default_graphs(self):
        # Q3 A: 그래프 6개를 이 순서로 등록하고, 처음에 켜는 것은 스펙트럼·성상도·히스토그램(A-06).
        self.assertEqual([spec.name for spec in view.default_specs()], list(view.GRAPH_ORDER))
        self.assertEqual(view.GRAPH_ORDER, (view.SPECTRUM, view.WATERFALL, view.CONSTELLATION, view.EYE,
                                            view.HISTOGRAM, view.TIME))
        self.assertEqual(sorted(view.GRAPH_TITLES), sorted(view.GRAPH_ORDER))
        self.assertEqual(view.DEFAULT_GRAPHS, (view.SPECTRUM, view.CONSTELLATION, view.HISTOGRAM))
        # FR-25 바탕: 신호 정보 없이 6개를 모두 켜도 모두 계산되거나 안내 글을 낸다.
        st = view.ViewSettings(fc_hz=915000000, fs_hz=FS, nfft=4096, navg=8, time_samples=2048)
        graphs = view.GraphSet(st)
        self.assertEqual(graphs.names(), list(view.GRAPH_ORDER))
        results = graphs.tick(FakeClient(tone(100000, -10, 40000)))
        self.assertEqual(sorted(results), sorted(list(view.GRAPH_ORDER) + ["power"]))
        spec = results[view.SPECTRUM]
        self.assertAlmostEqual(spec["peak_offset_hz"], 100000, delta=FS / 4096.0)   # FR-01: 분해능 1칸
        self.assertAlmostEqual(spec["peak_dbfs"], -10.0, delta=0.5)
        self.assertEqual(int(results[view.HISTOGRAM].i.sum()), 4096 * 8)
        self.assertEqual(len(results[view.TIME]["t_ms"]), 2048)
        self.assertEqual(results[view.WATERFALL]["rows"], 1)
        self.assertEqual((results[view.CONSTELLATION]["status"], results[view.CONSTELLATION]["mode"]), ("ok", "raw"))
        self.assertEqual((results[view.EYE]["status"], results[view.EYE]["message"]), ("need_rate", "심볼률 입력 필요"))

    def test_time_waveform_q_lags_i_by_90_degrees(self):
        # FR-34: 중심에서 +1 kHz 톤의 시간 파형은 주기 1 ms이고 Q가 I보다 90° 늦다.
        st = view.ViewSettings(fs_hz=FS, time_samples=4000, nfft=1024, navg=1)
        results = view.GraphSet(st, enabled=[view.TIME]).tick(FakeClient(tone(1000, -10, 6000)))
        wave = results[view.TIME]
        t = wave["t_ms"] / 1000.0
        ref = np.exp(-2j * np.pi * 1000.0 * t)
        phase_i = np.angle(np.sum(wave["i"] * ref))
        phase_q = np.angle(np.sum(wave["q"] * ref))
        lag = math.degrees((phase_i - phase_q + np.pi) % (2 * np.pi) - np.pi)
        self.assertAlmostEqual(lag, 90.0, delta=1.0)
        self.assertAlmostEqual(wave["t_ms"][1000], 1.0)       # 1000샘플 = 1 ms = 한 주기


class ConstellationTest(unittest.TestCase):
    """성상도와 눈 다이어그램의 상태(설계 3.1 "상태와 제어" 표)와 심볼 계산 연결."""

    def graphs(self, symbol_rate=None, enabled=(view.CONSTELLATION, view.EYE), fs=FS, timing=0, rolloff=0.35):
        st = view.ViewSettings(fs_hz=fs, nfft=1024, navg=1,
                               signal=view.SignalInfo(symbol_rate, rolloff, timing))
        return view.GraphSet(st, enabled=list(enabled))

    def test_received_iq_cw_radius(self):
        # FR-32 (CW): 심볼률이 없으면 최근 2048개 샘플을 풀스케일 기준으로. CW -10 dBFS는 반지름 10^(-10/20).
        # ± 0.5 %: int16 반올림 오차는 진폭(약 10362)의 0.01 % 미만이다.
        results = self.graphs().tick(FakeClient(tone(100000, -10, 40000)))
        const = results[view.CONSTELLATION]
        self.assertEqual((const["status"], const["mode"], const["count"]), ("ok", "raw", 2048))
        radius = np.abs(const["points"])
        want = 10.0 ** (-10.0 / 20.0)
        self.assertLessEqual(float(np.max(np.abs(radius / want - 1.0))), 0.005)
        self.assertLessEqual(float(np.std(radius) / np.mean(radius)), 0.01)   # 통합 시험의 기준(1 %)
        self.assertEqual(view.constellation_text(const), "2,048점(받은 IQ)")
        eye = results[view.EYE]
        self.assertEqual((eye["status"], eye["message"]), ("need_rate", "심볼률 입력 필요"))   # FR-36

    def test_rate_must_give_integer_sps(self):
        # A-03: fs 1 MS/s에서 300,000(sps 3.33)과 1,000,000(sps 1)은 맞지 않음. 점을 그리지 않고 같은 글을 보인다.
        for rate, sps in ((300000, "3.33"), (1000000, "1"), (3000000, "0.33")):
            results = self.graphs(rate).tick(FakeClient(tone(100000, -10, 40000)))
            text = "심볼률이 샘플률과 맞지 않음: sps = " + sps
            const, eye = results[view.CONSTELLATION], results[view.EYE]
            self.assertEqual((const["status"], const["points"], const["message"]), ("rate_mismatch", None, text))
            self.assertEqual((eye["status"], eye["message"]), ("rate_mismatch", text))
            self.assertEqual(view.constellation_text(const), text)
        self.assertEqual(view.sps_of(FS, 100000), 10)
        self.assertEqual(view.sps_of(FS, 500000), 2)
        for rate in (300000, 1000000, 0, None):
            self.assertIsNone(view.sps_of(FS, rate))

    def test_vector_through_graph_set(self):
        # 스냅숏의 끝 일부만 쓸 때(심볼 계산 구간 < 스냅숏) 첫 샘플 번호를 맞춰 심볼 시점을 고른다.
        # 벡터 끝 3샘플을 잘라 구간의 시작이 sps의 배수가 아니게 하고, 점 수를 100으로 줄여 시험한다.
        # 히스토그램(1024 x 8개)을 함께 켜서 스냅숏을 벡터 전체(4093개)로 만든다. 심볼 계산 구간(480개)
        # 앞의 3613개는 sps(4)의 배수가 아니므로, 첫 번호를 맞추지 않으면 심볼 시점이 1샘플 어긋난다.
        iq, meta = load_vector("qpsk-sps4-r035")
        iq = iq[:-3]
        client = FakeClient(iq, end_index=iq.shape[0])
        with mock.patch.object(view, "CONSTELLATION_POINTS", 100):
            graphs = self.graphs(meta["symbol_rate"], enabled=(view.CONSTELLATION, view.EYE, view.HISTOGRAM))
            graphs.settings.navg = 8
            self.assertEqual(graphs.settings.signal.symbol_samples(FS), (100 + 20) * 4)
            results = graphs.tick(client)
        self.assertEqual(client.requests, [(1024 * 8, 0)])                   # 벡터(4093개)보다 많이 달라고 함
        self.assertEqual((iq.shape[0] - (100 + 20) * 4) % 4, 1)
        const = results[view.CONSTELLATION]
        self.assertEqual((const["status"], const["mode"], const["count"]), ("ok", "symbols", 100))
        # 구간 첫 샘플 4093 - 480 = 3613. 필터 출력은 3653..4052, 심볼 시점 3656..4052 = 심볼 914..1013.
        k = np.arange(914, 1014)
        points = np.array([complex(p[0], p[1]) for p in meta["points"]])
        ref = points[np.asarray(meta["symbols"])[k - meta["first_symbol"]]]
        ref = ref / np.sqrt(np.mean(np.abs(ref) ** 2))
        self.assertLessEqual(float(np.sqrt(np.mean(np.abs(const["points"] - ref) ** 2))), 0.01)
        self.assertAlmostEqual(float(np.mean(np.abs(const["points"]) ** 2)), 1.0, delta=1e-12)
        eye = results[view.EYE]
        self.assertEqual(eye["status"], "ok")
        # 첫 심볼 시점(3656)은 -1심볼(3652)이, 마지막(4052)은 +1심볼(4056)이 필터 출력(3653..4052) 밖이라 뺀다.
        self.assertEqual(eye["traces"], 100 - 2)
        self.assertEqual(eye["x"].shape, (98 * 10,))
        self.assertEqual(view.constellation_text(const), "100점(심볼)")

    def test_symbols_once_per_tick(self):
        # 성상도와 눈이 같은 심볼 계산을 쓴다(갱신 한 번에 한 번). 둘 다 꺼지면 부르지 않는다(FR-38).
        iq, meta = load_vector("qpsk-sps4-r035")
        client = FakeClient(iq, end_index=iq.shape[0])
        with mock.patch.object(dsp, "matched_symbols", wraps=dsp.matched_symbols) as spy:
            graphs = self.graphs(meta["symbol_rate"], enabled=view.GRAPH_ORDER)
            graphs.tick(client)
            self.assertEqual(spy.call_count, 1)
            graphs.set_enabled(view.EYE, False)
            graphs.tick(client)
            self.assertEqual(spy.call_count, 2)
            graphs.set_enabled(view.CONSTELLATION, False)
            results = graphs.tick(client)
            self.assertEqual(spy.call_count, 2)
            self.assertNotIn(view.CONSTELLATION, results)
            graphs.set_enabled(view.EYE, True)                # 다시 켜면 다음 갱신에서 계산
            graphs.tick(client)
            self.assertEqual(spy.call_count, 3)
        with mock.patch.object(dsp, "matched_symbols", wraps=dsp.matched_symbols) as spy:
            self.graphs(None, enabled=view.GRAPH_ORDER).tick(client)     # 심볼률 없음: 부르지 않는다
            self.assertEqual(spy.call_count, 0)

    def test_states(self):
        rate = 250000
        iq, _meta = load_vector("qpsk-sps4-r035")
        cases = (
            (FakeClient(iq[:0], end_index=0), "empty", ""),
            (FakeClient(iq, end_index=iq.shape[0], contiguous=False), "gap", "이어지지 않은 구간: 건너뜀"),
            (FakeClient(iq[:80], end_index=80), "too_short", "샘플 모으는 중"),
        )
        for client, status, message in cases:
            results = self.graphs(rate).tick(client)
            for name in (view.CONSTELLATION, view.EYE):
                self.assertEqual((results[name]["status"], results[name]["message"]), (status, message), name)
        results = self.graphs(None).tick(FakeClient(iq[:0], end_index=0))   # 샘플 없음은 심볼률과 상관없이 비움
        self.assertEqual((results[view.CONSTELLATION]["status"], results[view.EYE]["status"]), ("empty", "empty"))

    def test_rate_too_low(self):
        # 구현 질문 Q1 A: sps 5958 이상은 상한(2^17) 안에서 필터 길이 + 2심볼(22 x sps + 1)을 채울 수 없으므로
        # "샘플 모으는 중" 대신 "심볼률이 너무 낮음"을 보이고 필터를 부르지 않는다. 5957은 2^17개로 그린다.
        self.assertEqual(view.SPS_DRAW_MAX, 5957)
        self.assertLessEqual(22 * 5957 + 1, 1 << 17)
        self.assertGreater(22 * 5958 + 1, 1 << 17)
        iq = tone(1000, -10, (1 << 17) + 1000, fs=595800)
        client = FakeClient(iq, end_index=iq.shape[0])
        with mock.patch.object(dsp, "matched_symbols", wraps=dsp.matched_symbols) as spy:
            results = self.graphs(100, fs=595800).tick(client)                 # sps 5958
            self.assertEqual(spy.call_count, 0)
        for name in (view.CONSTELLATION, view.EYE):
            self.assertEqual((results[name]["status"], results[name]["message"]),
                             ("rate_too_low", "심볼률이 너무 낮음: sps = 5958(5957 이하에서 그림)"), name)
        results = self.graphs(100, fs=595700).tick(client)                     # sps 5957
        for name in (view.CONSTELLATION, view.EYE):
            self.assertEqual(results[name]["status"], "ok", name)
        self.assertGreater(results[view.CONSTELLATION]["count"], 0)

    def test_needed_samples(self):
        # 심볼 계산 구간: min((2048 + 20) x sps, 2^17). 스냅숏은 켜진 그래프가 필요한 수의 최댓값.
        self.assertEqual(view.SignalInfo(100000).symbol_samples(FS), 2068 * 10)
        self.assertEqual(view.SignalInfo(1000).symbol_samples(FS), 1 << 17)          # sps 1000
        self.assertEqual(view.SignalInfo(300000).symbol_samples(FS), 0)
        self.assertEqual(view.SignalInfo(None).symbol_samples(FS), 0)
        graphs = self.graphs(1000, enabled=[view.CONSTELLATION])
        self.assertEqual(graphs.needed(), 1 << 17)
        graphs = self.graphs(None, enabled=[view.CONSTELLATION])
        self.assertEqual(graphs.needed(), 2048)
        graphs = self.graphs(100000, enabled=[view.EYE])
        self.assertEqual(graphs.needed(), 20680)


class WaterfallTest(unittest.TestCase):
    def test_rows_push_down_and_drop_oldest(self):
        fall = view.Waterfall(rows=256)
        self.assertEqual((fall.count, fall.width), (0, 0))
        for k in range(3):
            fall.push(np.full(8, float(k)))
        image = fall.image()
        self.assertEqual(image.shape, (256, 8))
        self.assertEqual(image.dtype, np.float32)
        self.assertEqual([float(image[r, 0]) for r in range(4)], [2.0, 1.0, 0.0, dsp.FLOOR_DBFS])   # 맨 위가 최근
        for k in range(3, 257):
            fall.push(np.full(8, float(k)))
        image = fall.image()
        self.assertEqual(fall.count, 256)
        self.assertEqual((float(image[0, 0]), float(image[255, 0])), (256.0, 1.0))   # 0번 줄은 빠졌다
        np.testing.assert_array_equal(image[:, 3], np.arange(256, 0, -1, dtype=np.float32))
        fall.push(np.zeros(4))                                 # 칸 수가 바뀌면 비우고 새로 잡는다
        self.assertEqual((fall.count, fall.width, fall.image().shape), (1, 4, (256, 4)))
        fall.clear()
        self.assertEqual(fall.count, 0)
        self.assertTrue(np.all(fall.image() == dsp.FLOOR_DBFS))
        with self.assertRaises(ValueError):
            fall.push(np.zeros((2, 2)))

    def top_peak_hz(self, result):
        """맨 위 줄에서 가장 큰 칸의 가운데 주파수(중심과의 차이, Hz)."""
        column = int(np.argmax(result["image"][0]))
        return result["x0_hz"] + (column + 0.5) * result["dx_hz"]

    def test_tone_moves_by_100khz(self):
        # FR-35 바탕: 톤을 +100 kHz 옮기면 맨 위 줄의 최댓값 칸이 100 kHz 옮겨 간다. ± 1칸(약 0.98 kHz).
        st = view.ViewSettings(fs_hz=FS, nfft=4096, navg=8)
        graphs = view.GraphSet(st, enabled=[view.WATERFALL])
        client = FakeClient(tone(100000, -10, 40000))
        first = graphs.tick(client)[view.WATERFALL]
        self.assertEqual((first["image"].shape, first["rows"], first["width"]), ((256, 1024), 1, 1024))
        self.assertAlmostEqual(first["dx_hz"], 4 * FS / 4096.0)                # 4칸씩 묶음
        self.assertAlmostEqual(first["x0_hz"], -(2048 + 0.5) * FS / 4096.0)
        self.assertLessEqual(abs(self.top_peak_hz(first) - 100000.0), first["dx_hz"])
        client.iq = tone(200000, -10, 40000)
        second = graphs.tick(client)[view.WATERFALL]
        self.assertEqual(second["rows"], 2)
        self.assertLessEqual(abs(self.top_peak_hz(second) - self.top_peak_hz(first) - 100000.0), second["dx_hz"])
        np.testing.assert_array_equal(second["image"][1], first["image"][0])   # 앞 줄은 한 줄 아래로 밀림

    def test_cleared_when_receiving_settings_change(self):
        # 수신 설정(중심, 샘플률)이나 FFT 크기가 바뀌거나, 새 스트림·새 클라이언트이면 쌓인 줄을 지운다.
        st = view.ViewSettings(fs_hz=FS, nfft=1024, navg=1)
        graphs = view.GraphSet(st, enabled=[view.WATERFALL])
        client = FakeClient(tone(100000, -10, 4096))

        def rows():
            return graphs.tick(client)[view.WATERFALL]["rows"]

        self.assertEqual([rows(), rows(), rows()], [1, 2, 3])
        st.fc_hz += 100000
        self.assertEqual([rows(), rows()], [1, 2])
        st.fs_hz = 2000000
        self.assertEqual(rows(), 1)
        st.nfft = 2048
        self.assertEqual(rows(), 1)
        client.stream = 2
        self.assertEqual(rows(), 1)
        client = FakeClient(client.iq, stream=2)              # 같은 스트림 번호라도 새 클라이언트
        self.assertEqual([rows(), rows()], [1, 2])
        graphs.set_enabled(view.WATERFALL, False)
        graphs.set_enabled(view.WATERFALL, True)              # 꺼져 있던 동안의 빈 시간을 잇지 않는다
        self.assertEqual(rows(), 1)

    def test_spectrum_computed_once(self):
        # 스펙트럼과 워터폴이 같은 계산을 쓴다. 스펙트럼이 꺼지고 워터폴만 켜져도 한 번(FR-38).
        client = FakeClient(tone(100000, -10, 40000))
        for enabled, calls in (([view.SPECTRUM, view.WATERFALL], 1), ([view.WATERFALL], 1),
                               ([view.SPECTRUM], 1), ([view.HISTOGRAM], 0)):
            with mock.patch.object(dsp, "spectrum_dbfs", wraps=dsp.spectrum_dbfs) as spy:
                view.GraphSet(view.ViewSettings(fs_hz=FS), enabled=enabled).tick(client)
                self.assertEqual(spy.call_count, calls, enabled)

    def test_color_range_input(self):
        self.assertEqual(view.parse_wf_range("-100", "0"), (-100.0, 0.0))
        self.assertEqual(view.parse_wf_range(" -150 ", "10"), (-150.0, 10.0))     # 양 끝 포함
        for low, high in (("0", "0"), ("-10", "-20"), ("-151", "0"), ("-100", "10.5"), ("a", "0"), ("", "0"),
                          ("-100", "nan"), ("-inf", "0")):
            with self.assertRaises(ValueError):
                view.parse_wf_range(low, high)
        self.assertEqual(view.WF_DEFAULT, (-100.0, 0.0))

    def test_waterfall_text(self):
        self.assertEqual(view.waterfall_text(20.0), "약 12.8초(256줄, 초당 20.0회 기준)")
        self.assertEqual(view.waterfall_text(0.0), "256줄")


class SignalInfoTest(unittest.TestCase):
    def test_parse_fields(self):
        self.assertIsNone(view.parse_symbol_rate(""))
        self.assertIsNone(view.parse_symbol_rate("  "))
        self.assertEqual(view.parse_symbol_rate("100000"), 100000)
        self.assertEqual(view.parse_symbol_rate(" 100,000 "), 100000)
        for bad in ("abc", "-5", "0", "1e5", "100000.0", "\uff11\uff10\uff10"):   # 전각 숫자도 거절
            with self.assertRaises(ValueError):
                view.parse_symbol_rate(bad)
        self.assertEqual(view.parse_rolloff("0.35"), 0.35)
        self.assertEqual((view.parse_rolloff("0.1"), view.parse_rolloff("1.0"), view.parse_rolloff("1")),
                         (0.1, 1.0, 1.0))
        for bad in ("1.2", "0.09", "0.355", "abc", "", "nan", "inf", "-0.35"):
            with self.assertRaises(ValueError):
                view.parse_rolloff(bad)
        self.assertEqual(view.parse_timing("3", 4), 3)
        self.assertEqual(view.parse_timing("7"), 7)          # sps를 모르면 범위는 보지 않는다
        for text, sps in (("4", 4), ("-1", 4), ("x", None), ("", None), ("1.5", None)):
            with self.assertRaises(ValueError):
                view.parse_timing(text, sps)

    def test_update_keeps_previous_value_on_error(self):
        # 형식이 틀린 칸은 이유를 내고 이전 값을 쓴다. 맞는 칸은 바꾼다.
        info = view.SignalInfo(100000, 0.35, 0)
        self.assertEqual(info.update("250000", "0.5", "3", FS), [])
        self.assertEqual((info.symbol_rate, info.rolloff, info.timing), (250000, 0.5, 3))
        errors = info.update("abc", "1.2", "x", FS)
        self.assertEqual([e.split(":")[0] for e in errors], ["심볼률", "롤오프", "타이밍"])
        self.assertEqual((info.symbol_rate, info.rolloff, info.timing), (250000, 0.5, 3))
        errors = info.update("", "0.35", "5", FS)              # 심볼률 없음: 타이밍 범위를 보지 않는다
        self.assertEqual(errors, [])
        self.assertEqual((info.symbol_rate, info.timing), (None, 5))
        errors = info.update("250000", "0.35", "4", FS)        # sps 4: 0–3
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("타이밍: 0–3"), errors[0])
        self.assertEqual((info.symbol_rate, info.timing), (250000, 5))

    def test_signal_text(self):
        st = view.ViewSettings(fs_hz=FS)
        self.assertEqual(view.signal_text(st), "심볼률 없음(성상도는 받은 IQ)")
        st.signal = view.SignalInfo(100000, 0.35, 0)
        self.assertEqual(view.signal_text(st), "심볼률 100,000 sym/s, sps 10, 롤오프 0.35, 타이밍 0")
        st.signal = view.SignalInfo(300000, 0.1, 2)
        self.assertEqual(view.signal_text(st), "심볼률 300,000 sym/s, sps 3.33(맞지 않음), 롤오프 0.10, 타이밍 2")


class ShownConfigTest(unittest.TestCase):
    def test_rejected_config_is_not_shown(self):
        # (1): 축과 "수신 설정"은 보드가 받아들인 설정만. 거부되면 마지막으로 받아들인 설정(없으면 시작할 때의
        # 기본)을 쓰고, 상태 칸에 거부된 설정과 이유를 보인다.
        shown = view.ShownConfig(CONFIG_1M)
        self.assertEqual(shown.shown(), CONFIG_1M)
        rejected = dict(CONFIG_1M, fs_hz=2000000)
        stats = dict(TextTest.base_stats(), state=icd.REJECTED, detail="보드가 설정을 거부함: EINVAL (-22)",
                     config=rejected)
        lines = dict(view.measurement_lines(stats, 0.0, None, 0.0, False, shown.shown()))
        self.assertEqual(lines["수신 설정"], view.config_text(CONFIG_1M))
        self.assertEqual(lines["상태"], "설정 거부 | 보드가 설정을 거부함: EINVAL (-22) | 거부된 설정: " +
                         view.config_text(rejected))
        self.assertIn("2 MS/s", lines["상태"])
        accepted = dict(CONFIG_1M, fc_hz=915100000)
        self.assertTrue(shown.accept(accepted))
        self.assertFalse(shown.accept(dict(accepted)))         # 같은 설정이면 축을 다시 정하지 않는다
        lines = dict(view.measurement_lines(stats, 0.0, None, 0.0, False, shown.shown()))
        self.assertEqual(lines["수신 설정"], view.config_text(accepted))
        self.assertEqual(shown.default, CONFIG_1M)


class LayoutTest(unittest.TestCase):
    def test_positions(self):
        all3 = view.layout_positions([view.SPECTRUM, view.HISTOGRAM, view.TIME])
        self.assertEqual(all3, [(view.SPECTRUM, 0, 0, 1, 2), (view.HISTOGRAM, 1, 0, 1, 1), (view.TIME, 1, 1, 1, 1)])
        self.assertEqual(view.layout_positions([view.SPECTRUM, view.TIME]),
                         [(view.SPECTRUM, 0, 0, 1, 2), (view.TIME, 1, 0, 1, 2)])
        self.assertEqual(view.layout_positions([view.HISTOGRAM, view.TIME]),
                         [(view.HISTOGRAM, 0, 0, 1, 1), (view.TIME, 0, 1, 1, 1)])
        self.assertEqual(view.layout_positions([]), [])
        self.assertEqual(view.layout_positions(list(view.GRAPH_ORDER)), [
            (view.SPECTRUM, 0, 0, 1, 2), (view.WATERFALL, 1, 0, 1, 2),
            (view.CONSTELLATION, 2, 0, 1, 1), (view.EYE, 2, 1, 1, 1),
            (view.HISTOGRAM, 3, 0, 1, 1), (view.TIME, 3, 1, 1, 1)])           # 모두 켜면 4줄
        self.assertEqual(view.layout_positions([view.WATERFALL, view.CONSTELLATION, view.EYE, view.TIME]), [
            (view.WATERFALL, 0, 0, 1, 2), (view.CONSTELLATION, 1, 0, 1, 1), (view.EYE, 1, 1, 1, 1),
            (view.TIME, 2, 0, 1, 2)])                                             # 하나만 남으면 줄을 다 쓴다

    def test_all_combinations(self):
        # Q3 A: 6개의 모든 켜기 조합(63가지)에서 자리가 겹치지 않고, 스펙트럼·워터폴은 한 줄을 다 쓰며
        # (스펙트럼이 위), 빈 줄 없이 위에서부터 채운다. 한 줄을 다 쓰는 그래프는 설계의 규칙을 그대로 적는다
        # (view.FULL_ROW를 쓰면 그 값이 틀려도 기대가 같이 바뀐다).
        full_row = (view.SPECTRUM, view.WATERFALL)
        count = 0
        for size in range(1, len(view.GRAPH_ORDER) + 1):
            for combo in itertools.combinations(view.GRAPH_ORDER, size):
                positions = view.layout_positions(list(combo))
                self.assertEqual(sorted(p[0] for p in positions), sorted(combo))
                cells, rows = set(), {}
                for name, row, col, rowspan, colspan in positions:
                    self.assertEqual(rowspan, 1)
                    self.assertIn((col, colspan), ((0, 2), (0, 1), (1, 1)), (combo, name))
                    for c in range(col, col + colspan):
                        self.assertNotIn((row, c), cells, (combo, name))
                        cells.add((row, c))
                    if name in full_row:
                        self.assertEqual((col, colspan), (0, 2), (combo, name))
                    rows[name] = row
                full = [name for name in combo if name in full_row]
                rest = len(combo) - len(full)
                self.assertEqual(set(rows.values()), set(range(len(full) + (rest + 1) // 2)), combo)
                if len(full) == 2:
                    self.assertLess(rows[view.SPECTRUM], rows[view.WATERFALL])
                count += 1
        self.assertEqual(count, 63)


class ParseTest(unittest.TestCase):
    def test_mhz(self):
        self.assertEqual(view.parse_mhz("915"), 915000000)
        self.assertEqual(view.parse_mhz(" 915.100001 "), 915100001)
        self.assertEqual(view.parse_mhz("6000.000000"), 6000000000)
        for bad in ("915.1000001", "abc", ""):
            with self.assertRaises(ValueError):
                view.parse_mhz(bad)

    def test_rate(self):
        self.assertEqual(view.parse_rate("1 MS/s"), 1000000)
        self.assertEqual(view.parse_rate("0.25 MS/s"), 250000)
        self.assertEqual(view.parse_rate("500 kS/s"), 500000)
        self.assertEqual(view.parse_rate("300000"), 300000)
        for bad in ("0.0000001 MS/s", "-1", "0", "fast"):
            with self.assertRaises(ValueError):
                view.parse_rate(bad)
        for hz in view.RATE_PRESETS:
            self.assertEqual(view.parse_rate(view.format_rate(hz)), hz)
        self.assertEqual(view.format_rate(250000), "0.25 MS/s")

    def test_int(self):
        self.assertEqual(view.parse_int(" 42 ", "x"), 42)
        with self.assertRaises(ValueError):
            view.parse_int("4.2", "x")


class TextTest(unittest.TestCase):
    def test_rf_ticks(self):
        # FR-31, 질문 Q1 A: 눈금 글자는 RF 주파수(MHz). 곡선은 중심과의 차이로 그린다.
        self.assertEqual(view.rf_tick_strings([-200000, 0, 200000], 200000, 915000000), ["914.8", "915.0", "915.2"])
        self.assertEqual(view.rf_tick_strings([25000, 50000], 25000, 915000000), ["915.025", "915.050"])
        self.assertEqual(view.rf_tick_strings([1], 1, 915000000), ["915.000001"])
        self.assertEqual(view.rf_tick_strings([1000000], 1000000, 2400000000), ["2401"])

    def test_peak_text(self):
        self.assertEqual(view.format_peak(915000000, 100000.0, -10.04), "915.100000 MHz (+100.000 kHz), -10.0 dBFS")

    @staticmethod
    def base_stats():
        return dict(state="수신 중", detail="", idle_s=0.0, lost_samples=0, order_errors=0, unverified_gaps=0,
                    format_errors=0, connects=1,
                    config=dict(fc_hz=915000000, fs_hz=1000000, bw_hz=1000000, ch_mask=3, gain_mode=0,
                                gain_db=0, pkt_samples=4096))

    def stats(self, **kwargs):
        base = self.base_stats()
        base.update(kwargs)
        return base

    def test_measurement_lines(self):
        results = {"power": -10.0, view.SPECTRUM: dict(peak_offset_hz=100000.0, peak_dbfs=-10.0)}
        lines = dict(view.measurement_lines(self.stats(), 1000012.0, results, 20.0, True))
        self.assertEqual(lines["수신 전력"], "-10.0 dBFS")
        self.assertEqual(lines["피크"], "915.100000 MHz (+100.000 kHz), -10.0 dBFS")
        self.assertEqual(lines["받은 샘플률"], "1,000,012 /s")
        self.assertIn("미확인 구간 0", lines["손실·오류"])
        self.assertIn("RX1+RX2", lines["수신 설정"])
        lines = dict(view.measurement_lines(self.stats(), 0.0, {"power": None}, 0.0, True))
        self.assertEqual(lines["수신 전력"], "신호 없음")               # FR-11: 모두 0
        self.assertEqual(lines["피크"], "스펙트럼 꺼짐")                 # FR-38: 끈 그래프는 계산하지 않는다
        lines = dict(view.measurement_lines(None, 0.0, None, 0.0, False))
        self.assertEqual(lines["상태"], "정지")

    def test_measurement_lines_new_rows(self):
        # 신호 정보, 성상도 점 수, 워터폴 시간 폭(설계 3.1 "측정값 칸에 더하는 것"). 앞 네 줄의 순서는 그대로.
        st = view.ViewSettings(fs_hz=FS, signal=view.SignalInfo(100000, 0.35, 0))
        names = [name for name, _text in view.measurement_lines(None, 0.0, None, 0.0, False, settings=st)]
        self.assertEqual(names, ["상태", "수신 설정", "수신 전력", "피크", "신호 정보", "성상도", "워터폴",
                                 "받은 샘플률", "손실·오류", "그리기"])
        results = {"power": -10.0, view.CONSTELLATION: dict(status="ok", mode="symbols", count=2048, message=""),
                   view.WATERFALL: dict(rows=10)}
        lines = dict(view.measurement_lines(self.stats(), 1e6, results, 20.0, True, settings=st))
        self.assertEqual(lines["신호 정보"], "심볼률 100,000 sym/s, sps 10, 롤오프 0.35, 타이밍 0")
        self.assertEqual(lines["성상도"], "2,048점(심볼)")
        self.assertEqual(lines["워터폴"], "약 12.8초(256줄, 초당 20.0회 기준)")
        lines = dict(view.measurement_lines(self.stats(), 1e6, {"power": -10.0}, 20.0, True, settings=st))
        self.assertEqual((lines["성상도"], lines["워터폴"]), ("꺼짐", "꺼짐"))
        lines = dict(view.measurement_lines(self.stats(state=icd.STOPPED), 0.0, None, 0.0, False, settings=st))
        self.assertEqual((lines["성상도"], lines["워터폴"], lines["수신 전력"]), ("-", "-", "-"))
        self.assertEqual(lines["신호 정보"], "심볼률 100,000 sym/s, sps 10, 롤오프 0.35, 타이밍 0")

    def test_idle_notice(self):
        self.assertEqual(view.state_text(self.stats(idle_s=1.9)), "수신 중")
        self.assertEqual(view.state_text(self.stats(idle_s=4.2)), "수신 중 (응답 없음 4초)")
        self.assertEqual(view.state_text(self.stats(state="연결 끊김", detail="EOFError: 보드가 연결을 닫음")),
                         "연결 끊김 | EOFError: 보드가 연결을 닫음")


class OptionsTest(unittest.TestCase):
    """실행 옵션(__main__.parse_args). 창을 띄우지 않아 PC에서도 돈다."""

    def parse_error(self, argv):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit):
                cli.parse_args(argv)
        return err.getvalue()

    def test_defaults(self):
        args = cli.parse_args([])
        self.assertEqual(args.graphs, [view.SPECTRUM, view.CONSTELLATION, view.HISTOGRAM])
        self.assertEqual((args.symbol_rate, args.rolloff, args.timing), (None, 0.35, 0))
        self.assertEqual((args.wf_min, args.wf_max), (-100.0, 0.0))

    def test_signal_and_waterfall_options(self):
        args = cli.parse_args(["--graphs", "waterfall,constellation,eye", "--symbol-rate", "100,000",
                               "--rolloff", "0.1", "--timing", "9", "--wf-min", "-120", "--wf-max", "-20"])
        self.assertEqual(args.graphs, [view.WATERFALL, view.CONSTELLATION, view.EYE])
        self.assertEqual((args.symbol_rate, args.rolloff, args.timing), (100000, 0.1, 9))
        self.assertEqual((args.wf_min, args.wf_max), (-120.0, -20.0))
        self.assertEqual(cli.parse_args(["--graphs", ""]).graphs, [])

    def test_bad_options(self):
        self.assertIn("--symbol-rate", self.parse_error(["--symbol-rate", "abc"]))
        self.assertIn("--rolloff", self.parse_error(["--rolloff", "1.2"]))
        self.assertIn("--timing", self.parse_error(["--symbol-rate", "100000", "--timing", "10"]))   # sps 10
        self.assertIn("--wf-min", self.parse_error(["--wf-min", "0", "--wf-max", "-10"]))
        self.assertIn("알 수 없는 그래프", self.parse_error(["--graphs", "spectrum,eyes"]))


class FpsTest(unittest.TestCase):
    def test_meter_and_summary(self):
        meter = view.FpsMeter(0.0)
        now = 0.0
        for second in range(12):
            for _ in range(10 + second):
                meter.frame()
            now += 1.0
            self.assertTrue(meter.update(now, receiving=second != 5))
        self.assertFalse(meter.update(now + 0.5, True))
        self.assertEqual(len(meter.history), 11)              # 수신하지 않던 1초는 빼고 기록
        summary = meter.summary(skip=1)
        self.assertEqual(summary["fps_n"], 10)
        self.assertEqual(summary["fps_min"], 11.0)
        self.assertEqual(summary["fps_p95"], 21.0)
        self.assertEqual(summary["fps_p5"], 11.0)
        self.assertEqual(view.percentile([1, 2, 3, 4], 50), 2)
        self.assertIsNone(view.percentile([], 95))
        self.assertEqual(view.FpsMeter(0.0).summary(), {})


class DrawDataTest(unittest.TestCase):
    def test_constellation_pairs(self):
        # 구현 질문 Q2 A: 성상도 점마다 아주 짧은 선 하나. 짝수 번째는 점 자리, 홀수 번째는 I만 CONSTELLATION_STUB만큼
        # 옮긴 자리. 길이가 0이면 Qt가 칸을 가로지르는 띠로 그린다(run-030). float32 점(1.4에 1e-8을 더하면 float32로는
        # 그대로)도 float64로 바꿔 더하므로 길이가 0이 되지 않는다.
        points = np.array([0.0 + 0.0j, 1.4 - 0.7j, -1.5 + 1.5j, 0.3 + 2.0j], dtype=np.complex64)
        x, y = view.constellation_pairs(points)
        self.assertEqual((x.dtype, y.dtype), (np.float64, np.float64))
        self.assertEqual((x.shape, y.shape), ((8,), (8,)))
        np.testing.assert_array_equal(x[0::2], points.real.astype(np.float64))
        np.testing.assert_array_equal(y[0::2], points.imag.astype(np.float64))
        np.testing.assert_array_equal(y[1::2], y[0::2])
        np.testing.assert_allclose(x[1::2] - x[0::2], view.CONSTELLATION_STUB, rtol=1e-6)
        x, y = view.constellation_pairs(np.zeros(0, dtype=np.complex128))
        self.assertEqual((x.shape, y.shape), ((0,), (0,)))
        # 길이: 데이터 1당 1000화소(젯슨 화면의 성상도 칸은 약 200–450)여도 1/1000화소 미만이고, Qt가 같은 점으로
        # 보는 차이(Qt 5.9는 1e-12, Qt 5.15는 값의 1e-12배)보다 ±1.5인 점에서 1000배 넘게 길다.
        self.assertLess(view.CONSTELLATION_STUB * 1000.0, 1e-3)
        self.assertGreater(view.CONSTELLATION_STUB, 1e-12 * 1.5 * 1000.0)

    def test_fit_window_size(self):
        # 결함 8: 처음 창 크기는 원하는 크기와 (사용 영역 - 창 테두리) 중 작은 쪽. 젯슨 화면은 사용 영역 1920x1054
        # (아래 패널 26줄), 창 테두리 좌우 2+2, 위 29, 아래 2(관찰, run-030).
        self.assertEqual(view.fit_window_size((1800, 1000), (1920, 1054), (4, 31)), (1800, 1000))
        self.assertEqual(view.fit_window_size((1800, 1000), (1366, 738), (4, 31)), (1362, 707))
        self.assertEqual(view.fit_window_size((1800, 1000), (2, 2), (4, 31)), (1, 1))

    def test_every(self):
        # 히스토그램 제목을 1초에 한 번 바꾸는 데 쓴다(구현 질문 Q2 A). 처음과 reset() 뒤 첫 번은 바로 참.
        every = view.Every(1.0)
        self.assertEqual([every.due(t) for t in (10.0, 10.5, 10.99, 11.0, 11.2, 12.5)],
                         [True, False, False, True, False, True])
        every.reset()
        self.assertTrue(every.due(12.6))
        self.assertFalse(every.due(12.7))



class UdpViewTest(unittest.TestCase):
    """UDP 모드의 화면 글자, 상태 줄, 요약, 실행 옵션(작업 261205 viewer-udp V1–V3, FR-12, FR-19, FR-22, FR-23)."""

    UDP = dict(transport_req="UDP", transport="UDP", transport_note="", udp_port=40123, data_msgs=2778,
               udp_lost=1, udp_late=2, udp_skipped=3, late_max_1s_ms=3.2)

    @staticmethod
    def stats(**kwargs):
        stats = TextTest.base_stats()
        stats.update(kwargs)
        return stats

    def test_v1_measurement_lines(self):
        base = dict(view.measurement_lines(self.stats(), 1000.0, None, 0.0, True))
        self.assertEqual(base["받은 샘플률"], "1,000 /s")                       # 키가 없으면 이전과 같다
        self.assertNotIn("전송", base["수신 설정"])
        self.assertNotIn("UDP", base["손실·오류"])
        lines = dict(view.measurement_lines(self.stats(**self.UDP), 1000.0, None, 0.0, True))
        self.assertEqual(lines["수신 설정"], base["수신 설정"] + " · 전송 UDP (포트 40123)")
        self.assertEqual(lines["받은 샘플률"], "1,000 /s · 늦음 최대 3.2 ms")
        self.assertEqual(lines["손실·오류"], base["손실·오류"] + "\nUDP: 받음 2,778  잃음 1  늦게 옴·중복 2  SG 건너뜀 3")
        tcp = dict(view.measurement_lines(self.stats(transport_req="UDP", transport="TCP",
                                                     transport_note="보드가 UDP를 받지 않음(−38)"),
                                          1000.0, None, 0.0, True))
        self.assertEqual(tcp["수신 설정"], base["수신 설정"] + " · 전송 TCP (보드가 UDP를 받지 않음(−38))")
        self.assertEqual(tcp["손실·오류"], base["손실·오류"])
        plain = dict(view.measurement_lines(self.stats(transport_req="TCP", transport="TCP", transport_note=""),
                                            1000.0, None, 0.0, True))
        self.assertEqual(plain["수신 설정"], base["수신 설정"] + " · 전송 TCP")
        before = dict(view.measurement_lines(self.stats(transport_req="UDP", transport="-", transport_note=""),
                                             0.0, None, 0.0, False))
        self.assertTrue(before["수신 설정"].endswith(" · 전송 UDP"), before["수신 설정"])

    def test_v2_status_line(self):
        from iqviewer import report
        old = "수신 중 | 1,000 샘플/s | 손실 0 | 순서 오류 0 | 미확인 구간 0 | 형식 오류 0 | 접속 1회"
        self.assertEqual(report.status_line(self.stats(), 1000.0), old)        # 키가 없으면 이전과 같다
        self.assertEqual(report.status_line(self.stats(**self.UDP), 1000.0),
                         old + " | 전송 UDP:40123 | 잃은 데이터그램 1 | 늦게 옴·중복 2 | SG 건너뜀 3 | 늦음 최대 3.2 ms")
        self.assertEqual(report.status_line(self.stats(transport_req="TCP", transport="TCP", late_max_1s_ms=0.5), 1000.0),
                         old + " | 늦음 최대 0.5 ms")                           # TCP를 고르면 전송 칸이 없다
        self.assertEqual(report.status_line(self.stats(transport_req="UDP", transport="TCP",
                                                       transport_note="TRANSPORT에 답이 없어 TCP로 다시 접속함",
                                                       late_max_1s_ms=None), 1000.0),
                         old + " | 전송 TCP (TRANSPORT에 답이 없어 TCP로 다시 접속함)")

    def test_v3_summary_keys(self):
        from iqviewer import report
        keys = ["transport_req", "transport", "transport_note", "udp_port", "udp_rcvbuf_req", "udp_rcvbuf", "udp_lost",
                "udp_late", "udp_skipped", "udp_after_stop", "udp_last_error", "late_count", "late_median_ms",
                "late_p95_ms", "late_max_ms", "late_below", "late_above"]
        args = cli.parse_args(["--transport", "udp"])
        summary = report.summarize(args, None, 1.0)
        self.assertTrue(set(keys) <= set(summary), set(keys) - set(summary))
        self.assertEqual((summary["transport_req"], summary["transport"], summary["pkt_samples"], summary["late_count"],
                          summary["late_median_ms"]), ("UDP", "-", 360, 0, None))

        class Fake(object):
            channels = [0]
            config = dict(CONFIG_1M, pkt_samples=360)

            def stats(self):
                out = dict(UdpViewTest.stats(**UdpViewTest.UDP), samples=10, bytes=0, link_errors=0, stream_id=1,
                           udp_rcvbuf_req=212992, udp_rcvbuf=425984, udp_after_stop=4, udp_last_error="x")
                out["detail"] = ""
                return out

            def latest(self, _count, _index=0):
                return np.zeros((0, 2), dtype=np.int16)

            def lateness_summary(self):
                return dict(late_count=5, late_median_ms=1.2, late_p95_ms=3.4, late_max_ms=5.6, late_below=0,
                            late_above=1)

        summary = report.summarize(cli.parse_args([]), Fake(), 1.0)
        self.assertEqual([summary[k] for k in keys],
                         ["UDP", "UDP", "", 40123, 212992, 425984, 1, 2, 3, 4, "x", 5, 1.2, 3.4, 5.6, 0, 1])

    def test_v3b_after_stop_is_read_after_stopping(self):
        """V3b: 요약의 udp_after_stop은 정지한 뒤의 값이다(다른 값은 정지 전, 3.4 J2에서 찾음)."""
        from iqviewer import report

        class Fake(object):
            def __init__(self):
                self.after = 0

            def stop(self):
                self.after = 7                  # STOP을 보낸 뒤 데이터그램 7개를 검사만 하고 버림
                return True

            def stats(self):
                return dict(state="정지", udp_after_stop=self.after)

        summary = report.finish(dict(udp_after_stop=0, data_msgs=10), Fake())
        self.assertEqual((summary["udp_after_stop"], summary["data_msgs"], summary["final_state"],
                          summary["stopped_cleanly"]), (7, 10, "정지", True))
        tcp = report.finish(dict(data_msgs=10), Fake())                 # 키가 없는 요약에는 넣지 않는다
        self.assertNotIn("udp_after_stop", tcp)

    def test_udp_options(self):
        """--transport와 --pkt-samples 기본값, UDP 크기 한도(FR-12, FR-19)."""
        args = cli.parse_args([])
        self.assertEqual((args.transport, args.pkt_samples, args.pkt_samples_given), ("tcp", 4096, False))
        self.assertEqual(cli.parse_args(["--transport", "udp"]).pkt_samples, 360)
        self.assertEqual(cli.parse_args(["--transport", "udp", "--ch-mask", "2"]).pkt_samples, 360)
        self.assertEqual(cli.parse_args(["--transport", "udp", "--ch-mask", "3"]).pkt_samples, 180)
        self.assertEqual(cli.parse_args(["--transport", "udp", "--pkt-samples", "100"]).pkt_samples, 100)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit):
                cli.parse_args(["--transport", "udp", "--ch-mask", "3", "--pkt-samples", "181"])
        self.assertIn("UDP에서는 1채널 360, 2채널 180 이하여야 합니다", err.getvalue())
        with mock.patch.object(icd, "IcdClient") as made:
            cli.make_client(cli.parse_args(["--transport", "udp"]))
        self.assertEqual(made.call_args[1], {"transport": "udp"})


class StatusStripTest(unittest.TestCase):
    """그래프 위에 늘 보이는 상태 줄의 글자와 구분(작업 261224-ui-review viewer-status FR-01–FR-06)."""

    stats = staticmethod(UdpViewTest.stats)

    def test_before_start(self):
        self.assertEqual(view.status_summary(None, 0.0, 0.0, False),
                         (view.LEVEL_IDLE, "정지 · [시작]을 누르면 받습니다"))

    def test_receiving(self):
        # 통계에 전송 방식 항목이 없으면(시험의 가짜 통계) 전송 방식을 적지 않는다.
        self.assertEqual(view.status_summary(self.stats(), 1000012.0, 20.0, True),
                         (view.LEVEL_OK, "수신 중 · 1,000,012 샘플/s · 손실 0 · 그리기 20.0회/s"))
        tcp = self.stats(transport_req="TCP", transport="TCP", transport_note="")
        self.assertEqual(view.status_summary(tcp, 1e6, 19.5, True),
                         (view.LEVEL_OK, "수신 중 · TCP · 1,000,000 샘플/s · 손실 0 · 그리기 19.5회/s"))
        udp = self.stats(**dict(UdpViewTest.UDP, udp_lost=0, udp_skipped=0))
        self.assertEqual(view.status_summary(udp, 1e6, 17.0, True),
                         (view.LEVEL_OK, "수신 중 · UDP · 1,000,000 샘플/s · 손실 0 · 그리기 17.0회/s"))
        level, text = view.status_summary(self.stats(idle_s=4.2), 0.0, 20.0, True)   # DATA가 2초 넘게 없음
        self.assertEqual(level, view.LEVEL_WARN)
        self.assertTrue(text.startswith("수신 중 (응답 없음 4초) · "), text)
        self.assertEqual(view.status_summary(self.stats(idle_s=1.9), 0.0, 20.0, True)[0], view.LEVEL_OK)

    def test_loss(self):
        # FR-04: 손실이 있었으면 주의, 지난 1초에 늘었으면 문제.
        lost = self.stats(lost_samples=4096)
        self.assertEqual(view.status_summary(lost, 1e6, 20.0, True),
                         (view.LEVEL_WARN, "수신 중 · 1,000,000 샘플/s · 손실 4,096샘플 · 그리기 20.0회/s"))
        self.assertEqual(view.status_summary(lost, 1e6, 20.0, True, growing=True),
                         (view.LEVEL_BAD, "수신 중 · 1,000,000 샘플/s · 늘고 있음: 손실 4,096샘플 · 그리기 20.0회/s"))
        udp = self.stats(**dict(UdpViewTest.UDP, lost_samples=360))
        self.assertEqual(view.status_summary(udp, 1000.0, 17.0, True), (
            view.LEVEL_WARN,
            "수신 중 · UDP · 1,000 샘플/s · 손실 360샘플(잃은 데이터그램 1, SG 건너뜀 3) · 그리기 17.0회/s"))
        errors = self.stats(order_errors=2, format_errors=1)
        self.assertEqual(view.status_summary(errors, 1e6, 20.0, True),
                         (view.LEVEL_WARN, "수신 중 · 1,000,000 샘플/s · 손실 0 · 순서·형식 오류 3 · 그리기 20.0회/s"))

    def test_transport_differs(self):
        # FR-03: UDP를 골랐는데 TCP로 받으면 까닭을 적고 주의로.
        stats = self.stats(transport_req="UDP", transport="TCP", transport_note="보드가 UDP를 받지 않음(−38)")
        self.assertEqual(view.status_summary(stats, 1e6, 20.0, True), (
            view.LEVEL_WARN,
            "수신 중 · TCP (UDP를 골랐으나 보드가 UDP를 받지 않음(−38)) · 1,000,000 샘플/s · 손실 0 · 그리기 20.0회/s"))

    def test_not_receiving(self):
        def summary(state, **kwargs):
            return view.status_summary(self.stats(state=state, **kwargs), 0.0, 0.0, False)

        self.assertEqual(summary(icd.STOPPED), (view.LEVEL_IDLE, "정지"))
        self.assertEqual(summary(icd.CONNECTING, detail="192.0.2.1:5000"), (view.LEVEL_WARN, "접속 중 · 192.0.2.1:5000"))
        self.assertEqual(summary(icd.DISCONNECTED, detail="timeout: timed out"),
                         (view.LEVEL_BAD, "연결 안 됨 · 응답 없음(시간 초과) [timeout: timed out]"))
        self.assertEqual(summary(icd.LOST, detail="EOFError: 보드가 연결을 닫음"),
                         (view.LEVEL_BAD, "연결 끊김 · EOFError: 보드가 연결을 닫음"))
        self.assertEqual(summary(icd.REJECTED, detail="보드가 설정을 거부함: EINVAL (-22)")[0], view.LEVEL_BAD)
        self.assertEqual(summary(icd.CLOSED)[0], view.LEVEL_BAD)
        for state in (icd.CONFIGURING, icd.STOPPING, icd.STOPPED_NO_ACK):
            self.assertEqual(summary(state)[0], view.LEVEL_WARN, state)
        # 정지인데 이유가 있으면 보드가 끝낸 것이다. 장애면 문제, 아니면 주의.
        self.assertEqual(summary(icd.STOPPED, detail="보드가 장애로 전송을 끝냄: EIO (-5)"),
                         (view.LEVEL_BAD, "정지 · 보드가 장애로 전송을 끝냄: EIO (-5)"))
        self.assertEqual(summary(icd.STOPPED, detail="보드가 전송을 끝냄")[0], view.LEVEL_WARN)
        # 이유(reason)가 따로 있으면 그것으로 가른다: 안내(notice)만 있는 정지는 회색.
        self.assertEqual(summary(icd.STOPPED, detail="안내", reason="")[0], view.LEVEL_IDLE)
        # 사용자가 정지해 ACK(STOP)을 받은 것은 정상이다(회색). status가 0이 아니면 주의.
        self.assertEqual(summary(icd.STOPPED, detail="ACK(STOP) 받음", reason="ACK(STOP) 받음"),
                         (view.LEVEL_IDLE, "정지 · ACK(STOP) 받음"))
        self.assertEqual(summary(icd.STOPPED, detail="ACK(STOP) 받음, status -5 (EIO)",
                                 reason="ACK(STOP) 받음, status -5 (EIO)")[0], view.LEVEL_WARN)
        # 화면 타이머가 수신 중이 아니라고 본 갱신(receiving False)에서는 수신 중의 글자를 만들지 않는다.
        self.assertEqual(view.status_summary(self.stats(), 1e6, 20.0, False), (view.LEVEL_WARN, "수신 중"))

    def test_failure_stays_while_retrying(self):
        # 실패한 뒤 다시 접속하는 동안에도 앞선 실패를 남겨 빨강으로 둔다(젯슨에서 써 보고 더함).
        memory = view.FailureMemory()
        self.assertEqual(memory.update(None), "")
        connecting = self.stats(state=icd.CONNECTING, detail="192.0.2.1:5001")
        self.assertEqual(memory.update(connecting), "")                       # 첫 시도: 앞선 실패가 없다
        self.assertEqual(view.status_summary(connecting, 0.0, 0.0, False, failure=memory.text),
                         (view.LEVEL_WARN, "접속 중 · 192.0.2.1:5001"))
        failed = self.stats(state=icd.DISCONNECTED, detail="timeout: timed out")
        self.assertEqual(memory.update(failed), "연결 안 됨, 응답 없음(시간 초과) [timeout: timed out]")
        self.assertEqual(view.status_summary(connecting, 0.0, 0.0, False, failure=memory.update(connecting)), (
            view.LEVEL_BAD,
            "접속 중 · 192.0.2.1:5001 · 앞선 시도: 연결 안 됨, 응답 없음(시간 초과) [timeout: timed out]"))
        configuring = self.stats(state=icd.CONFIGURING)
        self.assertEqual(view.status_summary(configuring, 0.0, 0.0, False, failure=memory.update(configuring))[0],
                         view.LEVEL_BAD)
        self.assertEqual(memory.update(self.stats()), "")                     # 수신 중이 되면 잊는다
        self.assertEqual(memory.update(connecting), "")
        self.assertEqual(memory.update(self.stats(state=icd.LOST)), "연결 끊김")
        self.assertEqual(memory.update(self.stats(state=icd.STOPPED)), "")    # 정지하면 잊는다
        # 수신 중의 글자에는 넣지 않는다.
        self.assertEqual(view.status_summary(self.stats(), 1e6, 20.0, True, failure="연결 끊김")[0], view.LEVEL_OK)

    def test_friendly_reason(self):
        self.assertEqual(view.friendly_reason(""), "")
        self.assertEqual(view.friendly_reason("timeout: timed out"), "응답 없음(시간 초과) [timeout: timed out]")
        self.assertEqual(view.friendly_reason("ConnectionRefusedError: [Errno 111] Connection refused"),
                         "접속 거부(보드 프로그램이 떠 있지 않거나 포트가 다름) "
                         "[ConnectionRefusedError: [Errno 111] Connection refused]")
        self.assertTrue(view.friendly_reason("OSError: [Errno 113] No route to host").startswith(
            "주소로 가는 길 없음(케이블과 주소 확인) ["))
        self.assertTrue(view.friendly_reason("OSError: [Errno 101] Network is unreachable").startswith(
            "주소로 가는 길 없음"))
        self.assertEqual(view.friendly_reason("보드가 전송을 끝냄"), "보드가 전송을 끝냄")   # 모르는 글자는 그대로

    def test_loss_watch(self):
        watch = view.LossWatch()
        self.assertFalse(watch.update(self.stats()))
        self.assertTrue(watch.update(self.stats(lost_samples=360)))           # 늘었다
        self.assertFalse(watch.update(self.stats(lost_samples=360)))          # 그대로
        self.assertTrue(watch.update(self.stats(lost_samples=360, udp_lost=1)))
        self.assertTrue(watch.update(self.stats(lost_samples=360, udp_lost=1, udp_skipped=360)))
        self.assertTrue(watch.update(self.stats(lost_samples=360, udp_lost=1, udp_skipped=360, format_errors=1)))
        self.assertFalse(watch.update(self.stats()))                          # 줄어든 것은 늘어난 것이 아니다
        self.assertTrue(view.LossWatch().update(self.stats(lost_samples=1)))  # 새로 만들면 0부터: 첫 1초의 손실도 잡는다

    def test_stale_text(self):
        self.assertEqual(view.stale_text(self.stats(state=icd.STOPPED)), "정지 · 마지막으로 받은 그림")
        self.assertEqual(view.stale_text(self.stats(state=icd.DISCONNECTED)), "연결 안 됨 · 마지막으로 받은 그림")
        self.assertEqual(view.stale_text(None), "정지 · 마지막으로 받은 그림")


class LayoutStretchTest(unittest.TestCase):
    """격자의 줄 높이 비율과 최소 높이(작업 261224-ui-review viewer-layout FR-07, FR-08)."""

    def test_stretch_follows_rows(self):
        self.assertEqual(view.layout_stretch([]), [])
        self.assertEqual(view.layout_stretch(list(view.GRAPH_ORDER)), [3, 3, 4, 4])
        self.assertEqual(view.layout_stretch(list(view.DEFAULT_GRAPHS)), [3, 4])
        self.assertEqual(view.layout_stretch([view.HISTOGRAM]), [4])
        self.assertEqual(view.layout_stretch([view.WATERFALL, view.CONSTELLATION, view.EYE, view.TIME]), [3, 4, 4])
        for count in range(len(view.GRAPH_ORDER) + 1):
            for combo in itertools.combinations(view.GRAPH_ORDER, count):
                rows = set(row for _name, row, _c, _rs, _cs in view.layout_positions(list(combo)))
                self.assertEqual(len(view.layout_stretch(list(combo))), len(rows), combo)

    def test_min_height(self):
        # 가장 낮은 줄이 MIN_ROW_HEIGHT가 되는 높이. 줄 사이 간격은 따로 더한다.
        self.assertEqual(view.layout_min_height([]), 0)
        self.assertEqual(view.layout_min_height([4]), 140)
        self.assertEqual(view.layout_min_height([3, 4]), 327)                # 140 * 7 / 3 = 326.67
        self.assertEqual(view.layout_min_height([3, 3, 4, 4], spacing=6), 654 + 18)   # 140 * 14 / 3 = 653.33
        self.assertGreaterEqual(654 * 3 / 14.0, view.MIN_ROW_HEIGHT)                  # 가장 낮은 줄이 140 이상

if __name__ == "__main__":
    unittest.main()
