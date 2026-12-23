# -*- coding: utf-8 -*-
"""261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-09(젯슨): UDP가 언제 끊겼는지 젯슨 쪽에서 본다.

정한 간격마다 젯슨 시계의 시각, 커널의 UDP 셈(/proc/net/snmp의 InDatagrams, RcvbufErrors),
USB 네트워크 장치(rndis0, usb0)의 carrier 값을 한 줄로 남긴다. InDatagrams가 더 늘지 않는 첫 때가
젯슨이 마지막 데이터그램을 받은 때다(간격만큼의 오차). Python 3.6, 표준 라이브러리만 쓴다.

사용: python3 nfr09_watch.py <기록 파일> <초> [간격 초=0.05]
"""
import sys
import time


def udp_counts():
    with open("/proc/net/snmp") as f:
        rows = [line.split() for line in f if line.startswith("Udp:")]
    values = dict(zip(rows[0][1:], rows[1][1:]))
    return values.get("InDatagrams", "?"), values.get("RcvbufErrors", "?")


def carrier(name):
    try:
        with open("/sys/class/net/{}/carrier".format(name)) as f:
            return f.read().strip()
    except (IOError, OSError):
        return "x"


def main():
    path = sys.argv[1]
    seconds = float(sys.argv[2])
    step = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
    end = time.time() + seconds
    with open(path, "w") as out:
        out.write("time in_datagrams rcvbuf_errors rndis0 usb0\n")
        while True:
            now = time.time()
            if now >= end:
                break
            got, errs = udp_counts()
            out.write("{:.3f} {} {} {} {}\n".format(now, got, errs, carrier("rndis0"), carrier("usb0")))
            out.flush()
            time.sleep(step)


if __name__ == "__main__":
    main()
