"""스펙트럼, 수신 전력, 히스토그램, 시간 축, 워터폴 줄이기, 정합 필터·심볼·눈 다이어그램 계산 시험.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
심볼 계산은 MATLAB 신호원(SignalSource)으로 만든 시험 벡터 sw/shared/test-vectors/sg-signals/를 쓴다.
젯슨으로 옮길 때 그 폴더도 같은 상대 위치에 옮긴다.
"""
import json
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import dsp  # noqa: E402

FS = 1000000
NFFT = 4096
FULL = 32767.0
VECTOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "shared",
                          "test-vectors", "sg-signals")
VECTORS = ("qpsk-sps4-r035", "16qam-sps8-r010", "64qam-sps10-r035", "8psk-sps2-r100")


def load_vector(name):
    """시험 벡터 -> (iq int16 (n, 2), 설정 dict). 형식은 벡터 폴더의 README.md."""
    with open(os.path.join(VECTOR_DIR, name + ".json"), encoding="utf-8") as f:
        meta = json.load(f)
    iq = np.fromfile(os.path.join(VECTOR_DIR, meta["iq_file"]), dtype="<i2").reshape(-1, 2)
    if iq.shape[0] != meta["samples"]:
        raise ValueError("{}: 샘플 수 {}가 JSON의 {}와 다름".format(name, iq.shape[0], meta["samples"]))
    return iq, meta


def symbol_check(meta, filtered, picks, scale, believed_first, timing=0):
    """matched_symbols의 결과를 시험 벡터의 심볼 번호와 비교한다.

    believed_first: 함수에 준 first_index. 심볼 번호 k는 함수가 믿는 스트림 안 번호로 정한다.
    -> (EVM, 판정이 모두 맞는가, 심볼 번호 k 배열).
    EVM: 받은 값(평균 전력 1로 정규화됨)과 기준점의 차이의 RMS. 기준점 열도 같은 심볼들의 평균 전력이
    1이 되게 나눈다(1000개 안팎이면 QAM의 표본 평균 전력이 1에서 1–2 % 벗어나 EVM에 섞이므로).
    """
    sps = meta["sps"]
    stream_index = believed_first + dsp.RRC_SPAN * sps // 2 + picks
    k = (stream_index - timing) // sps
    want = np.asarray(meta["symbols"])[k - meta["first_symbol"]]
    points = np.array([complex(p[0], p[1]) for p in meta["points"]])
    z = filtered[picks] * scale
    decided = np.argmin(np.abs(z[:, np.newaxis] - points[np.newaxis, :]), axis=1)
    ref = points[want]
    ref = ref / np.sqrt(np.mean(np.abs(ref) ** 2))
    evm = float(np.sqrt(np.mean(np.abs(z - ref) ** 2)))
    return evm, bool(np.all(decided == want)), k


def tone(freq_hz, level_dbfs, count, fs=FS, full_scale=FULL):
    """int16으로 반올림한 CW 톤. (count, 2)"""
    n = np.arange(count)
    amp = full_scale * 10.0 ** (level_dbfs / 20.0)
    phase = 2.0 * np.pi * freq_hz * n / fs
    return np.stack((np.round(amp * np.cos(phase)), np.round(amp * np.sin(phase))), axis=1).astype(np.int16)


class SpectrumTest(unittest.TestCase):
    def check_tone(self, freq_hz, level_dbfs, **kwargs):
        iq = tone(freq_hz, level_dbfs, NFFT * 8)
        spectrum = dsp.spectrum_dbfs(iq, FULL, NFFT, 8, **kwargs)
        peak = dsp.peak_bin(spectrum)
        axis = dsp.freq_axis(FS, NFFT)
        self.assertLessEqual(abs(axis[peak] - freq_hz), FS / NFFT / 2.0 + 1e-6, freq_hz)
        self.assertAlmostEqual(dsp.tone_level_dbfs(spectrum, peak), level_dbfs, delta=0.5)
        return spectrum, peak

    def test_tone_on_bin_centre(self):
        bin_hz = FS / NFFT
        for k in (410, -1024, 1, 0, -2048, 2047):
            spectrum, peak = self.check_tone(k * bin_hz, -10.0)
            self.assertEqual(peak, NFFT // 2 + k)
            self.assertAlmostEqual(spectrum[peak], -10.0, delta=0.05)      # 칸 가운데면 피크 값도 맞다
            self.assertAlmostEqual(dsp.tone_level_dbfs(spectrum, peak), -10.0, delta=0.05)

    def test_tone_between_bins(self):
        bin_hz = FS / NFFT
        for k in (410.5, -1024.5, 100.25, -300.75):
            spectrum, peak = self.check_tone(k * bin_hz, -10.0)
            self.assertAlmostEqual(dsp.tone_level_dbfs(spectrum, peak), -10.0, delta=0.1)
        # 반 칸 어긋나면 피크 한 칸의 값은 약 1.4 dB 낮다. 그래서 주변 칸을 합한다.
        spectrum, peak = self.check_tone(410.5 * bin_hz, -10.0)
        self.assertAlmostEqual(spectrum[peak], -11.42, delta=0.1)

    def test_design_case_100khz(self):
        # 통합 시험의 조건: 1 MS/s에서 +100 kHz, -10 dBFS (칸 사이에 놓인다)
        for level in (-10.0, 0.0, -40.0):
            self.check_tone(100000.0, level)
        self.check_tone(-250000.0, -20.0)

    def test_full_scale_setting(self):
        iq = tone(100000.0, -10.0, NFFT * 8)
        spectrum = dsp.spectrum_dbfs(iq, FULL / 2.0, NFFT, 8)
        peak = dsp.peak_bin(spectrum)
        self.assertAlmostEqual(dsp.tone_level_dbfs(spectrum, peak), -10.0 + 6.02, delta=0.1)

    def test_uses_latest_samples(self):
        old = tone(-200000.0, 0.0, NFFT * 20)
        new = tone(150000.0, -30.0, NFFT * 8)
        spectrum = dsp.spectrum_dbfs(np.concatenate((old, new)), FULL, NFFT, 8)
        self.assertAlmostEqual(dsp.freq_axis(FS, NFFT)[dsp.peak_bin(spectrum)], 150000.0, delta=FS / NFFT)

    def test_short_input(self):
        self.assertIsNone(dsp.spectrum_dbfs(tone(1e5, -10.0, NFFT - 1), FULL, NFFT, 8))
        self.assertIsNone(dsp.spectrum_dbfs(np.zeros((0, 2), dtype=np.int16), FULL, NFFT, 8))
        self.assertIsNone(dsp.find_tone(np.zeros((10, 2), dtype=np.int16), FS))
        # 평균 횟수만큼 없으면 있는 만큼만 쓴다. 구간에 걸치는 나머지는 버린다.
        spectrum = dsp.spectrum_dbfs(tone(1e5, -10.0, NFFT * 2 + 100), FULL, NFFT, 8)
        self.assertEqual(spectrum.shape, (NFFT,))
        self.assertAlmostEqual(dsp.tone_level_dbfs(spectrum, dsp.peak_bin(spectrum)), -10.0, delta=0.1)

    def test_zeros_do_not_produce_inf(self):
        spectrum = dsp.spectrum_dbfs(np.zeros((NFFT * 8, 2), dtype=np.int16), FULL, NFFT, 8)
        self.assertTrue(np.all(np.isfinite(spectrum)))
        self.assertTrue(np.all(spectrum <= dsp.FLOOR_DBFS + 1e-9))
        self.assertTrue(np.isfinite(dsp.tone_level_dbfs(spectrum, 0)))

    def test_noise_floor_of_quantized_tone(self):
        spectrum, peak = self.check_tone(100000.0, -10.0)
        far = np.abs(np.arange(NFFT) - peak) > 50
        self.assertLess(np.max(spectrum[far]), -90.0)

    def test_freq_axis(self):
        axis = dsp.freq_axis(FS, NFFT)
        self.assertEqual(len(axis), NFFT)
        self.assertEqual(axis[0], -FS / 2.0)
        self.assertEqual(axis[NFFT // 2], 0.0)
        self.assertAlmostEqual(axis[-1], FS / 2.0 - float(FS) / NFFT)

    def test_find_tone(self):
        freq, level = dsp.find_tone(tone(-125000.0, -3.0, NFFT * 8), FS)
        self.assertAlmostEqual(freq, -125000.0, delta=FS / NFFT)
        self.assertAlmostEqual(level, -3.0, delta=0.1)

    def test_bad_arguments(self):
        good = tone(1e5, -10.0, NFFT)
        for nfft in (0, 4, 1000, 4097):
            with self.assertRaises(ValueError):
                dsp.spectrum_dbfs(good, FULL, nfft, 1)
        with self.assertRaises(ValueError):
            dsp.to_complex(np.zeros(16, dtype=np.int16))
        with self.assertRaises(ValueError):
            dsp.to_complex(np.zeros((16, 3), dtype=np.int16))

    def test_peak_near_edge_wraps(self):
        spectrum = np.full(NFFT, -100.0)
        spectrum[0] = -10.0
        self.assertTrue(np.isfinite(dsp.tone_level_dbfs(spectrum, 0)))
        spectrum[0], spectrum[-1] = -100.0, -10.0
        self.assertTrue(np.isfinite(dsp.tone_level_dbfs(spectrum, NFFT - 1)))


class PowerTest(unittest.TestCase):
    def test_tone_power(self):
        # 톤의 평균 전력은 int16 반올림 말고는 오차가 없다(반올림 잡음은 신호보다 약 88 dB 낮음).
        for level in (-10.0, -30.0, 0.0):
            self.assertAlmostEqual(dsp.power_dbfs(tone(12345, level, 32768)), level, delta=0.01)

    def test_full_scale_setting(self):
        iq = tone(1000, 0.0, 4096, full_scale=2047.0)          # 12비트 풀스케일
        self.assertAlmostEqual(dsp.power_dbfs(iq, 2047.0), 0.0, delta=0.01)

    def test_zeros_and_empty_are_no_signal(self):
        self.assertIsNone(dsp.power_dbfs(np.zeros((1000, 2), dtype=np.int16)))
        self.assertIsNone(dsp.power_dbfs(np.zeros((0, 2), dtype=np.int16)))


def normal_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class HistogramTest(unittest.TestCase):
    def test_bins_and_ends(self):
        iq = np.array([[-32767, 32767], [0, 0], [32767, -32767], [-32768, 100], [255, -256]], dtype=np.int16)
        h = dsp.histogram_iq(iq, FULL, 128)
        self.assertEqual(len(h.edges), 129)
        self.assertEqual((h.edges[0], h.edges[-1]), (-FULL, FULL))
        self.assertEqual((int(h.i.sum()), int(h.q.sum())), (5, 5))
        self.assertEqual((int(h.i[0]), int(h.i[-1])), (2, 1))   # -32767, -32768은 맨 왼쪽, 32767은 맨 오른쪽
        self.assertEqual((int(h.q[0]), int(h.q[-1])), (1, 1))
        self.assertAlmostEqual(h.end_fraction, 5.0 / 10.0)
        self.assertEqual(int(h.i[64]), 2)                         # 0과 255는 가운데 바로 오른쪽 칸(폭 512)

    def test_clipped_values_pile_up_at_ends(self):
        # FR-33: 클리핑이 생기는 신호에서 양 끝 칸에 값이 몰린다.
        phase = 2.0 * np.pi * 1000 * np.arange(32768) / FS
        amp = FULL * 10.0 ** (3.0 / 20.0)                      # +3 dBFS: 풀스케일을 넘는다
        iq = np.clip(np.round(amp * np.stack((np.cos(phase), np.sin(phase)), axis=1)), -32767, 32767).astype(np.int16)
        h = dsp.histogram_iq(iq, FULL)
        self.assertGreater(h.end_fraction, 0.2)
        self.assertGreater(h.i[0], h.i[1:-1].max())
        self.assertGreater(h.i[-1], h.i[1:-1].max())

    def test_gaussian_noise_matches_normal_distribution(self):
        # 칸별 개수가 정규분포의 기대 개수와 4σ(포아송 흔들림) 안에서 맞고, 표준편차가 설정값과 맞는다.
        sigma, n = 3000.0, 1 << 16
        rng = np.random.RandomState(7)
        iq = np.round(rng.normal(0.0, sigma, (n, 2))).astype(np.int16)
        h = dsp.histogram_iq(iq, FULL, 128)
        for counts in (h.i, h.q):
            for k in range(1, 127):
                lo, hi = h.edges[k] - 0.5, h.edges[k + 1] - 0.5      # 정수 값이 들어가는 경계
                expected = n * (normal_cdf(hi / sigma) - normal_cdf(lo / sigma))
                self.assertLessEqual(abs(counts[k] - expected), 4.0 * math.sqrt(expected) + 1.0, (k, counts[k], expected))
        for value in h.std:
            self.assertAlmostEqual(value / sigma, 1.0, delta=0.01)    # 2^16개에서 표준오차 약 0.3 %
        for value in h.mean:
            self.assertLess(abs(value), 4.0 * sigma / math.sqrt(n))
        self.assertLess(h.end_fraction, 1e-4)

    def test_empty_and_bad_input(self):
        h = dsp.histogram_iq(np.zeros((0, 2), dtype=np.int16))
        self.assertEqual((int(h.i.sum()), h.end_fraction), (0, 0.0))
        with self.assertRaises(ValueError):
            dsp.histogram_iq(np.zeros(10, dtype=np.int16))
        with self.assertRaises(ValueError):
            dsp.histogram_iq(np.zeros((10, 2), dtype=np.int16), FULL, 1)


class TimeAxisTest(unittest.TestCase):
    def test_axis(self):
        t = dsp.time_axis_ms(2048, 1000000)
        self.assertEqual(len(t), 2048)
        self.assertEqual(t[0], 0.0)
        self.assertAlmostEqual(t[-1], 2.047)
        self.assertAlmostEqual(dsp.time_axis_ms(5, 250000)[1], 0.004)


class DecimateTest(unittest.TestCase):
    def test_keeps_one_bin_tone(self):
        # FR-35: 4096칸을 1024칸으로 줄여도 한 칸짜리 톤이 남는다(최댓값으로 묶음).
        row = np.full(4096, -100.0)
        row[1234] = -10.0
        out = dsp.decimate_max(row, 1024)
        self.assertEqual(out.shape, (1024,))
        self.assertEqual(int(np.argmax(out)), 1234 // 4)
        self.assertEqual(float(out[1234 // 4]), -10.0)
        self.assertEqual(float(np.min(out)), -100.0)
        self.assertEqual(dsp.max_group(4096, 1024), 4)
        self.assertEqual(dsp.max_group(2048, 1024), 2)

    def test_short_and_uneven_rows(self):
        row = np.arange(1024, dtype=np.float64)
        np.testing.assert_array_equal(dsp.decimate_max(row, 1024), row)   # 1024칸 이하는 그대로
        row = np.arange(1025, dtype=np.float64)
        out = dsp.decimate_max(row, 1024)                                 # 2칸씩, 마지막은 1칸
        self.assertEqual(out.shape, (513,))
        self.assertEqual((out[0], out[511], out[512]), (1.0, 1023.0, 1024.0))
        with self.assertRaises(ValueError):
            dsp.decimate_max(np.zeros((2, 2)))


class RrcTest(unittest.TestCase):
    def test_matches_matlab_rcosdesign(self):
        # MATLAB rcosdesign(롤오프, 20, sps, "sqrt") 값(rrc-taps.json, 17자리)과 계수마다 1e-12 안.
        # 두 구현 모두 배정밀도이고 JSON의 표현 오차는 1e-16 수준이다. 특이점이 샘플에 걸리는
        # 롤오프 0.1·0.25(모든 sps), 1.0(sps 4, 8)을 포함한다.
        with open(os.path.join(VECTOR_DIR, "rrc-taps.json"), encoding="utf-8") as f:
            table = json.load(f)
        self.assertEqual(table["span"], dsp.RRC_SPAN)
        self.assertEqual(len(table["taps"]), 12)
        for entry in table["taps"]:
            want = np.array(entry["values"])
            got = dsp.rrc_taps(entry["rolloff"], entry["sps"], table["span"])
            self.assertEqual(got.shape, (table["span"] * entry["sps"] + 1,))
            self.assertLessEqual(float(np.max(np.abs(got - want))), 1e-12, (entry["rolloff"], entry["sps"]))
            self.assertAlmostEqual(float(np.sum(got ** 2)), 1.0, delta=1e-12)      # 에너지 1
            self.assertLessEqual(float(np.max(np.abs(got - got[::-1]))), 1e-12)   # 좌우 대칭

    def test_singular_points_are_finite(self):
        for rolloff, sps in ((0.25, 4), (0.1, 8), (1.0, 4), (0.5, 2)):
            taps = dsp.rrc_taps(rolloff, sps)
            self.assertTrue(np.all(np.isfinite(taps)), (rolloff, sps))

    def test_bad_arguments(self):
        for rolloff, sps, span in ((0.0, 4, 20), (1.2, 4, 20), (0.35, 0, 20), (0.35, 3, 3)):
            with self.assertRaises(ValueError):
                dsp.rrc_taps(rolloff, sps, span)


class MatchedSymbolsTest(unittest.TestCase):
    def run_vector(self, name, cut=0, first_shift=0, timing=0):
        iq, meta = load_vector(name)
        believed = cut + first_shift
        filtered, picks, scale, status = dsp.matched_symbols(
            iq[cut:], believed, meta["fs_hz"], meta["symbol_rate"], meta["rolloff"], timing, meta["full_scale"])
        self.assertEqual(status, "ok", name)
        return meta, filtered, picks, scale, symbol_check(meta, filtered, picks, scale, believed, timing)

    def test_vectors_give_seed_symbols(self):
        # FR-32 바탕: MATLAB 신호원의 파형 4개에서 고른 심볼이 씨앗의 심볼 번호와 같은 순서이고 EVM 1 % 이하.
        # 1 %는 FR-02 (1)과 같은 기준. 길이 20심볼의 잘림 EVM은 최대 0.59 %(sg-signals 3.2).
        for name in VECTORS:
            meta, filtered, picks, scale, (evm, all_right, k) = self.run_vector(name)
            sps = meta["sps"]
            symbols = meta["samples"] // sps
            self.assertTrue(all_right, name)
            self.assertLessEqual(evm, 0.01, name)
            # 양 끝 10심볼을 버린 나머지 심볼을 모두, 차례대로 골랐다.
            np.testing.assert_array_equal(k, np.arange(dsp.RRC_SPAN // 2, symbols - dsp.RRC_SPAN // 2))
            self.assertAlmostEqual(float(np.mean(np.abs(filtered[picks] * scale) ** 2)), 1.0, delta=1e-12)

    def test_snapshot_not_on_symbol_boundary(self):
        # 스냅숏이 sps의 배수가 아닌 곳(3샘플 뒤)에서 시작해도 first_index를 맞춰 주면 같은 심볼 시점의
        # 같은 값이 나온다(같은 합성곱이므로 차이는 FFT 반올림 수준. 1e-9는 값(약 0.3)보다 8자리 작음).
        for name in ("qpsk-sps4-r035", "64qam-sps10-r035"):
            _meta, f0, p0, _s0, (_e0, _r0, k0) = self.run_vector(name)
            _meta, f3, p3, _s3, (evm, all_right, k3) = self.run_vector(name, cut=3)
            self.assertTrue(all_right, name)
            self.assertLessEqual(evm, 0.01, name)
            common, i0, i3 = _common(k0, k3)
            self.assertGreater(len(common), 700, name)
            np.testing.assert_allclose(f3[p3[i3]], f0[p0[i0]], rtol=0, atol=1e-9)

    def test_wrong_timing_or_index_fails(self):
        # 시험이 실패할 수 있는지: sps 8에서 타이밍을 2샘플 틀리거나 first_index를 1 틀리게 주면 EVM이 10 %를
        # 넘는다(sg-signals에서 2샘플 어긋남이 10 %를 넘은 것과 같은 확인).
        _meta, _f, _p, _s, (evm, _right, _k) = self.run_vector("16qam-sps8-r010", timing=2)
        self.assertGreater(evm, 0.10)
        _meta, _f, _p, _s, (evm, _right, _k) = self.run_vector("16qam-sps8-r010", first_shift=1)
        self.assertGreater(evm, 0.10)

    def test_rate_must_give_integer_sps(self):
        # A-03: fs 1 MS/s에서 심볼률 300,000(sps 3.33), 1,000,000(sps 1)은 맞지 않음. 빈칸은 view가 받은 IQ로.
        iq, _meta = load_vector("qpsk-sps4-r035")
        for rate in (300000, 1000000, 2000000, 0):
            filtered, picks, scale, status = dsp.matched_symbols(iq, 0, FS, rate, 0.35)
            self.assertEqual(status, "rate_mismatch", rate)
            self.assertEqual((filtered.shape[0], picks.shape[0], scale), (0, 0, 0.0))
        self.assertEqual(dsp.matched_symbols(iq, 0, FS, 500000, 0.35)[3], "ok")     # sps 2
        with self.assertRaises(ValueError):
            dsp.matched_symbols(iq, 0, FS, None, 0.35)

    def test_too_short(self):
        # 필터 길이(20 x sps + 1) + 2심볼보다 적으면 "too_short". sps가 아주 커도 계수를 만들지 않는다.
        iq, _meta = load_vector("qpsk-sps4-r035")
        need = dsp.RRC_SPAN * 4 + 1 + 2 * 4
        self.assertEqual(dsp.matched_symbols(iq[:need - 1], 0, FS, 250000, 0.35)[3], "too_short")
        self.assertEqual(dsp.matched_symbols(iq[:need], 0, FS, 250000, 0.35)[3], "ok")
        self.assertEqual(dsp.matched_symbols(iq, 0, FS, 1, 0.35)[3], "too_short")   # sps 1,000,000

    def test_zeros_give_zero_scale(self):
        filtered, picks, scale, status = dsp.matched_symbols(np.zeros((4096, 2), dtype=np.int16), 0, FS, 250000, 0.35)
        self.assertEqual((status, scale), ("ok", 0.0))
        self.assertTrue(np.all(filtered == 0))


def _common(a, b):
    """두 정렬된 정수 배열의 공통 값과 각 배열에서의 위치.

    np.intersect1d(..., return_indices=True)는 numpy 1.15부터라 젯슨(1.13)에서 쓸 수 없다.
    """
    common = np.array(sorted(set(a.tolist()) & set(b.tolist())), dtype=a.dtype)
    return common, np.searchsorted(a, common), np.searchsorted(b, common)


class EyeTest(unittest.TestCase):
    def test_qpsk_eye_opens_at_symbol_time(self):
        # FR-36 바탕: QPSK(롤오프 0.35)에서 심볼 시점(가운데)의 I 값은 ±1/√2 근처에 모이고(표준편차 / 평균
        # 크기 5 % 이하: 잘림 EVM 0.6 % 이하보다 넉넉함), 반 심볼 어긋난 곳은 그보다 넓게 퍼진다.
        iq, meta = load_vector("qpsk-sps4-r035")
        filtered, picks, scale, _status = dsp.matched_symbols(iq, 0, FS, meta["symbol_rate"], meta["rolloff"])
        x, i, q = dsp.eye_traces(filtered, picks, 4, count=200, max_points=32)
        width = 2 * 4 + 1 + 1                                 # -4..+4 샘플과 NaN
        self.assertEqual(x.shape, (200 * width,))
        for values in (x, i, q):
            rows = values.reshape(200, width)
            self.assertTrue(np.all(np.isnan(rows[:, -1])))    # 구간마다 끝에 NaN
            self.assertTrue(np.all(np.isfinite(rows[:, :-1])))
        rows_x = x.reshape(200, width)
        np.testing.assert_allclose(rows_x[0, :-1], np.arange(-4, 5) / 4.0)
        traces = i.reshape(200, width)[:, :-1] * scale
        centre = np.abs(traces[:, 4])
        self.assertAlmostEqual(float(np.mean(centre)), 1.0 / math.sqrt(2.0), delta=0.02)
        self.assertLessEqual(float(np.std(centre) / np.mean(centre)), 0.05)
        for k in (2, 6):                                      # ±0.5 심볼
            off = np.abs(traces[:, k])
            self.assertGreater(float(np.std(off) / np.mean(off)), 4.0 * float(np.std(centre) / np.mean(centre)))
        # 최근 200개: 마지막 구간의 가운데가 앞뒤 1심볼이 남는 마지막 심볼 시점이다.
        usable = picks[(picks - 4 >= 0) & (picks + 4 < len(filtered))]
        self.assertAlmostEqual(float(traces[-1, 4]), float(filtered[usable[-1]].real * scale))

    def test_points_per_symbol_limit(self):
        # sps 100이면 ceil(100/32) = 4샘플 간격: 2심볼에 51점(심볼당 25칸, 32 이하). 가운데 점이 들어간다.
        filtered = (np.arange(3000) + 1j * np.arange(3000)).astype(np.complex128)
        picks = np.arange(50, 3000, 100)
        x, i, _q = dsp.eye_traces(filtered, picks, 100, count=200, max_points=32)
        rows = x.reshape(-1, 52)
        self.assertEqual(rows.shape[0], 28)                   # 앞뒤 100샘플이 남는 심볼 시점(150..2850)
        self.assertLessEqual((rows.shape[1] - 2) / 2.0, 32)
        np.testing.assert_allclose(rows[0, :-1], np.arange(-100, 101, 4) / 100.0)
        self.assertEqual(float(i.reshape(-1, 52)[0, 25]), 150.0)
        # sps 33: 2샘플 간격이어도 가운데(0)가 들어가고 ±32샘플까지 그린다.
        x, _i, _q = dsp.eye_traces(filtered, np.arange(40, 3000, 33), 33, count=5)
        rows = x.reshape(5, -1)[:, :-1]
        self.assertIn(0.0, rows[0].tolist())
        self.assertLessEqual((rows.shape[1] - 1) / 2.0, 32)

    def test_count_and_short_input(self):
        filtered = np.zeros(100, dtype=np.complex128)
        x, i, q = dsp.eye_traces(filtered, np.arange(4, 100, 8), 8, count=3)
        self.assertEqual(int(np.count_nonzero(np.isnan(x))), 3)
        x, i, q = dsp.eye_traces(filtered, np.array([3, 97]), 8, count=200)   # 앞뒤 1심볼이 없음
        self.assertEqual((x.shape, i.shape, q.shape), ((0,), (0,), (0,)))


if __name__ == "__main__":
    unittest.main()
