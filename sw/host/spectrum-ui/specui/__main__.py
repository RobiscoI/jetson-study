"""PC 스펙트럼 화면 실행:  python -m specui [옵션]   (sw/host/spectrum-ui에서)

젯슨이 보내는 결과(SPF1)를 받아 스펙트럼과 워터폴을 그린다. 보기만 하고 젯슨의 설정은 바꾸지 않는다.
--no-gui를 주면 창 없이 받으며 상태를 1초마다 적고, 끝날 때 "SPECUI {...}" 한 줄로 요약한다(측정용).
"""
import argparse
import collections
import json
import sys
import time

import numpy as np

import specframe

from . import link
from . import model

JETSON_USB_HOST = "192.168.55.1"        # USB 네트워크에서 젯슨의 주소(docs/environment.md)
KEEP = 100000                           # 간격과 늦음을 구하려고 남겨 두는 결과 수(초당 20장이면 83분)


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="python -m specui", description="젯슨이 보내는 스펙트럼 결과(SPF1)를 PC에서 본다")
    p.add_argument("--host", default=JETSON_USB_HOST, help="젯슨의 주소. 기본은 USB 네트워크의 %(default)s")
    p.add_argument("--port", type=int, default=specframe.DEFAULT_PORT, help="기본 %(default)s")
    p.add_argument("--start", action="store_true", help="창이 뜨자마자 접속한다")
    p.add_argument("--no-gui", action="store_true", help="창 없이 받기만 한다(측정용)")
    p.add_argument("--duration", type=float, default=0.0,
                   help="이 시간(초) 뒤에 끝낸다. 0이면 끌 때까지. 창 없이 받을 때는 첫 결과부터 잰다")
    p.add_argument("--screenshot", default="", help="창을 닫을 때 화면을 이 파일(PNG)로 저장한다")
    args = p.parse_args(argv)
    if not args.host.strip():
        p.error("--host가 비어 있습니다")
    if not 1 <= args.port <= 65535:
        p.error("--port는 1–65535여야 합니다")
    if args.duration < 0:
        p.error("--duration은 0 이상이어야 합니다")
    return args


def _spread(values):
    """중앙값, 95번째 백분위수, 최댓값. 값이 없으면 None."""
    if not len(values):
        return None
    return {"median": round(float(np.median(values)), 3), "p95": round(float(np.percentile(values, 95)), 3),
            "max": round(float(np.max(values)), 3)}


class Record(object):
    """창 없는 실행의 측정: 첫 결과를 받은 때부터 seconds초(0이면 끝까지) 동안의 결과를 센다."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.first = None                       # 첫 결과를 받은 시각
        self.last = None                        # 창(재는 구간) 안의 마지막 결과: (머리, 평균, 순간 최대)
        self.count = 0                          # 첫 결과 뒤에 받은 결과 수
        self.bytes = 0
        self.frames_match = True                # 계산한 프레임 수가 맞는가. 신호가 끊긴 적이 있으면 None(셈할 수 없음)
        self._previous = None                   # 앞 결과의 (순번, 첫 샘플 번호)
        self._times = collections.deque(maxlen=KEEP)
        self._lateness = collections.deque(maxlen=KEEP)

    def add(self, header, avg, peak, now):
        """SpecLink의 on_message."""
        if not header.n_traces:
            return
        if self.first is None:
            self.first = now
        elif 0 < self.seconds < now - self.first:
            return
        else:
            self.count += 1
            self.bytes += specframe.HEADER.size + specframe.body_len(header)
        self._times.append(now)
        self._lateness.append(header.lateness_us / 1e3)
        # 신호가 끊긴 적이 없으면 받은 샘플 수에서 계산했어야 할 프레임 수가 정해진다(docs/interface.md)
        if self.frames_match and self._after_gap(header):
            self.frames_match = None
        elif self.frames_match and header.frames_done != (header.samples_in - header.nfft) // header.hop + 1:
            self.frames_match = False
        self._previous = (header.seq, header.first_sample)
        self.last = (header, avg, peak)

    def _after_gap(self, header):
        """이 결과까지 신호가 끊긴 적이 있는가."""
        if header.samples_lost or header.samples_dropped:
            return True
        if self._previous is not None and header.seq == self._previous[0] + 1:
            return bool(header.flags & specframe.FLAG_AFTER_GAP) or header.first_sample < self._previous[1]
        # 앞 결과를 못 봤으면 번호로 안다. 끊긴 적이 있으면 이 결과의 끝 샘플 번호와 받은 샘플 수가 어긋난다
        end = header.first_sample + (header.frames - 1) * header.hop + header.nfft
        return not 0 <= header.samples_in - end < header.hop

    def over(self, now):
        return self.first is not None and 0 < self.seconds < now - self.first

    def summary(self, now):
        if self.first is None:
            return {}
        header, avg, peak = self.last
        window = min(now - self.first, self.seconds or float("inf"))    # 일찍 끝냈으면 실제로 잰 시간

        def tone(found):
            return {"offset_hz": round(found[0], 1), "level_dbfs": round(found[1], 2)}
        return {
            "window_s": round(window, 3), "results_per_s": round(self.count / window, 3),
            "bytes_per_s": round(self.bytes / window, 1),
            "interval_ms": _spread(1e3 * np.diff(self._times)), "lateness_ms": _spread(self._lateness),
            "avg_peak": tone(model.peak_of(header, avg)), "max_peak": tone(model.highest_of(header, peak)),
            "frames_match": self.frames_match,
            "frames_done": header.frames_done, "samples_in": header.samples_in,
            "samples_lost": header.samples_lost, "samples_dropped": header.samples_dropped,
            "fc_hz": header.fc_hz, "fs_hz": header.fs_hz, "nfft": header.nfft, "hop": header.hop,
            "device": "GPU" if header.flags & specframe.FLAG_GPU else "CPU"}


def run_headless(args):
    record = Record(args.duration)
    receiver = link.SpecLink(args.host, args.port, record.add)
    watch = model.LossWatch()
    began = printed = link.clock()
    receiver.start()
    try:
        while receiver.running():
            time.sleep(0.02)
            now = link.clock()
            if now - printed >= 1.0:
                printed += 1.0
                stats = receiver.stats()
                print("{} {}".format(time.strftime("%H:%M:%S"), model.status_summary(stats, watch.update(stats))[1]))
                sys.stdout.flush()
            if record.over(now) or record.first is None and 0 < args.duration <= now - began:
                break
    except KeyboardInterrupt:
        pass
    now = link.clock()
    stats = receiver.stats()
    summary = {key: stats[key] for key in ("results", "missed", "restarts", "bytes", "connects", "format_errors")}
    summary.update(link=stats["state"], state=model.status_summary(stats)[1])
    summary["elapsed_s"] = round(now - began, 3)
    receiver.stop()
    summary.update(record.summary(now))
    return summary


def main(argv=None):
    """-> 끝나는 값: 0 정상, 1 받거나 그리다 난 내부 오류, 3 결과를 하나도 받지 못함(창 없이 받을 때만). 틀린 옵션은 2."""
    args = parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")      # 파일로 넘길 때의 글자표에 없는 글자 때문에 멈추지 않게
    if args.no_gui:
        summary = run_headless(args)
    else:
        from . import window                          # PyQt5와 pyqtgraph는 창을 쓸 때만 불러온다
        summary = window.run(args)
    summary.update(host=args.host, port=args.port)
    print("SPECUI " + json.dumps(summary, ensure_ascii=False, sort_keys=True))
    if summary.get("link") == link.FAILED or summary.get("failure"):
        return 1
    return 3 if args.no_gui and not summary["results"] else 0


if __name__ == "__main__":
    sys.exit(main())
