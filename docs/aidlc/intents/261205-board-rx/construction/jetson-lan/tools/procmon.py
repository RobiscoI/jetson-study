# -*- coding: utf-8 -*-
"""한 프로세스의 CPU 시간과 메모리를 interval초마다 적는다(젯슨 Python 3.6, pidstat 대신).

  python3 procmon.py <pid> <간격 초> <출력 파일>

/proc/<pid>/stat의 utime(14번째), stime(15번째) 필드(클록 틱)와 /proc/<pid>/status의 VmRSS, VmHWM(kB).
프로세스가 끝나면 멈춘다. 시각은 time.time()(젯슨 시계).
"""
import io
import os
import sys
import time


def sample(pid, hz):
    with io.open("/proc/{}/stat".format(pid), "r") as f:
        stat = f.read()
    rest = stat.rsplit(") ", 1)[1].split()     # rest[0]은 3번째 필드(state)
    cpu = (int(rest[11]) + int(rest[12])) / float(hz)
    rss = hwm = None
    with io.open("/proc/{}/status".format(pid), "r") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1])
            elif line.startswith("VmHWM:"):
                hwm = int(line.split()[1])
    return cpu, rss, hwm


def main():
    pid, interval, path = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    hz = os.sysconf("SC_CLK_TCK")
    with io.open(path, "w", encoding="utf-8") as out:
        out.write(u"t\tcpu_s\trss_kb\thwm_kb\n")
        while True:
            t = time.time()
            try:
                cpu, rss, hwm = sample(pid, hz)
            except (IOError, OSError, IndexError, ValueError):
                break
            out.write(u"{:.3f}\t{:.2f}\t{}\t{}\n".format(t, cpu, rss, hwm))
            out.flush()
            time.sleep(max(0.0, interval - (time.time() - t)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
