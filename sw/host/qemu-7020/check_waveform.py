"""QEMU를 거쳐 받은 IQ가 내보낸 파형 파일과 샘플까지 같은지 견준다.

  python check_waveform.py <파형.iq16> <capture 폴더>

파형은 run_qemu.ps1 -Waveform으로 넣은 파일이고, capture 폴더는 pc_client.py의 --output이다. 가짜 보드는 파형을 처음부터
돌려 가며 내고 펌웨어는 START 뒤의 DMA 블록 둘을 버리므로, 받은 첫 샘플은 파형의 첫 샘플이 아니다. 먼저 파형의 어디부터
받았는지 찾고, 거기서 끝까지(파형의 끝에서 처음으로 돌아가는 자리 포함) 견준다. 모두 같고 빠진 것이 없으면 0을 돌려준다.
PC에서 쓴다(numpy 필요).
"""
import json
import os
import sys

import numpy as np

KEY = 256       # 시작 위치를 찾을 때 견주는 샘플 수


def find_start(wave, iq):
    """iq의 처음 KEY개가 wave의 몇 번째 샘플부터인지. 그런 자리가 없으면 None."""
    key = iq[:KEY]
    looped = np.concatenate([wave, wave[:KEY]])
    for at in np.flatnonzero((wave == key[0]).all(axis=1)):
        if np.array_equal(looped[at:at + len(key)], key):
            return int(at)
    return None


def compare(wave, iq):
    """한 채널의 (시작 위치, 다른 샘플 수). wave와 iq는 (샘플, 2)이다."""
    start = find_start(wave, iq)
    if start is None:
        return None, len(iq)
    expected = np.take(wave, np.arange(start, start + len(iq)), axis=0, mode="wrap")
    return start, int((expected != iq).any(axis=1).sum())


def main(argv):
    wave = np.fromfile(argv[0], "<i2").reshape(-1, 2)
    with open(os.path.join(argv[1], "capture.json"), encoding="utf-8") as f:
        meta = json.load(f)
    iq = np.fromfile(os.path.join(argv[1], "capture.cs16"), "<i2").reshape(-1, meta["num_ch"], 2)
    bad = meta["first_sample_gaps"] + meta["seq_errors"]
    for c in range(meta["num_ch"]):
        start, different = compare(wave, iq[:, c])
        bad += different
        print("채널 {}: {:,}샘플(파형 {:.2f}바퀴), 시작 위치 {}, 다른 샘플 {:,}".format(
            c + 1, len(iq), len(iq) / len(wave), "없음" if start is None else "{:,}".format(start), different))
    print("{}: 끊김 {}, seq 오류 {}".format("FAIL" if bad else "PASS", meta["first_sample_gaps"], meta["seq_errors"]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
