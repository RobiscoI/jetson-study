"""스펙트럼 계산 시험.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import dsp  # noqa: E402

FS = 1000000
NFFT = 4096
FULL = 32767.0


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


if __name__ == "__main__":
    unittest.main()
