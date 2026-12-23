"""261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-05: 수신 스레드가 DATA 하나를 처리하는 시간을 잰다.

표시기 코드를 고치지 않는다. 실행할 때 IcdClient의 두 함수를 시간 재는 함수로 감싼 뒤 표시기를 그대로 돌린다.
- UDP: _on_datagram(데이터그램 하나의 검사, seq 판정, 원형 버퍼에 넣기). 소켓에서 꺼내는 시간(recvfrom_into)은 뺀다.
- TCP: _on_data(DATA 하나의 머리 검사, 원형 버퍼에 넣기). 소켓에서 받는 시간(recv_into, 기다림 포함)은 뺀다.
감싼 함수가 들이는 시간(시각을 두 번 읽고 기록하는 것)이 측정값과 수신 스레드의 부하에 더해진다. 그래서 손실과
늦은 정도는 이 도구 없이 잰 회차(nfr03.sh)의 값을 쓰고, 이 도구의 회차에서는 처리 시간만 읽는다.

사용(젯슨, 표시기 폴더에서. PYTHONPATH는 run_viewer.sh와 같게 둔다. nfr05.sh가 그렇게 부른다):
    python3 nfr05_probe.py <결과 json> [표시기 옵션 ...]
Python 3.6.9, numpy만 쓴다.
"""
import array
import json
import os
import sys
import time


def _wrap(cls, name, store):
    original = getattr(cls, name)
    add = store.append
    clock = time.perf_counter

    def timed(self, *args, **kwargs):
        began = clock()
        result = original(self, *args, **kwargs)
        add(clock() - began)
        return result

    setattr(cls, name, timed)


def _summary(values):
    import numpy as np
    us = np.frombuffer(values, dtype=np.float32).astype(np.float64) * 1e6
    return dict(n=int(us.size), median_us=round(float(np.median(us)), 2), p95_us=round(float(np.percentile(us, 95)), 2),
                p99_us=round(float(np.percentile(us, 99)), 2), max_us=round(float(us.max()), 1),
                mean_us=round(float(us.mean()), 2), total_s=round(float(us.sum()) / 1e6, 3))


def _timer_cost():
    """시각을 두 번 읽고 기록하는 데 드는 시간(측정값에 더해지는 양의 어림). 빈 함수를 감싸 20,000번 잰다."""
    class Empty(object):
        def call(self):
            return None

    store = array.array("f")
    _wrap(Empty, "call", store)
    obj = Empty()
    for _ in range(20000):
        obj.call()
    return _summary(store)


def main():
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__)
        return 64
    out_path, argv = sys.argv[1], sys.argv[2:]
    sys.path.insert(0, os.getcwd())
    from iqviewer import client as icd
    from iqviewer import __main__ as app

    stores = dict(udp_on_datagram=array.array("f"), tcp_on_data=array.array("f"))
    _wrap(icd.IcdClient, "_on_datagram", stores["udp_on_datagram"])
    _wrap(icd.IcdClient, "_on_data", stores["tcp_on_data"])
    code = app.main(argv)
    result = dict(timer_cost=_timer_cost())
    for key, values in stores.items():
        if len(values):
            result[key] = _summary(values)
    text = json.dumps(result, sort_keys=True)
    print("PROC " + text)
    with open(out_path, "w") as handle:
        handle.write(text + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
