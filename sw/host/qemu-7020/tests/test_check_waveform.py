"""check_waveform.py 단위 시험 (PC, 합성 데이터)."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import check_waveform as cw


def waveform(samples=65536, seed=1):
    return np.random.default_rng(seed).integers(-2047, 2048, (samples, 2)).astype("<i2")


def received(wave, start, samples):
    """가짜 보드처럼 wave를 start부터 돌려 가며 samples개 낸 것."""
    return np.take(wave, np.arange(start, start + samples), axis=0, mode="wrap")


class CompareTest(unittest.TestCase):
    def test_same_samples_across_the_wrap(self):
        wave = waveform()
        self.assertEqual(cw.compare(wave, received(wave, 65000, 200000)), (65000, 0))

    def test_one_changed_sample_is_counted(self):
        wave = waveform()
        iq = received(wave, 10, 70000)
        iq[69999, 1] ^= 1
        self.assertEqual(cw.compare(wave, iq), (10, 1))

    def test_one_lost_sample_breaks_the_rest(self):
        wave = waveform()
        iq = np.delete(received(wave, 0, 70000), 40000, axis=0)
        start, different = cw.compare(wave, iq)
        self.assertEqual(start, 0)
        self.assertGreater(different, 29000)

    def test_other_waveform_has_no_start(self):
        self.assertEqual(cw.compare(waveform(seed=1), waveform(seed=2)), (None, 65536))


class MainTest(unittest.TestCase):
    def run_main(self, iq, gaps=0, seq_errors=0):
        """iq: (샘플, 채널, 2). pc_client.py가 쓰는 두 파일을 만들어 main()을 돌린다."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "wave.iq16")
            waveform().tofile(path)
            iq.tofile(os.path.join(folder, "capture.cs16"))
            with open(os.path.join(folder, "capture.json"), "w") as f:
                json.dump({"num_ch": iq.shape[1], "first_sample_gaps": gaps, "seq_errors": seq_errors}, f)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cw.main([path, folder])
            return code, out.getvalue()

    def test_two_equal_channels_pass(self):
        one = received(waveform(), 32768, 100000)
        code, text = self.run_main(np.stack([one, one], axis=1))
        self.assertEqual(code, 0, text)
        self.assertEqual(text.count("다른 샘플 0"), 2)

    def test_bad_second_channel_fails(self):
        one = received(waveform(), 32768, 100000)
        two = one.copy()
        two[5000, 0] += 1
        code, text = self.run_main(np.stack([one, two], axis=1))
        self.assertEqual(code, 1, text)

    def test_gap_reported_by_the_client_fails(self):
        iq = received(waveform(), 0, 100000)[:, np.newaxis]
        self.assertEqual(self.run_main(iq)[0], 0)
        self.assertEqual(self.run_main(iq, gaps=1)[0], 1)
        self.assertEqual(self.run_main(iq, seq_errors=1)[0], 1)


if __name__ == "__main__":
    unittest.main()
