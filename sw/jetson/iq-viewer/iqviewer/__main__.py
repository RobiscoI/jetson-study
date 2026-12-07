"""표시기 실행:  python3 -m iqviewer [옵션]

수신 설정(중심 주파수, 샘플률 등)은 표시기가 정해 CONFIG로 보낸다. 창에서는 옵션 값이 수신 설정
칸의 처음 값이 되고, --start를 주면 창이 뜨자마자 시작한다(주지 않으면 [시작]을 기다린다).
--no-gui를 주면 창 없이 바로 받기 시작하고 통계를 1초마다 출력한다.
--transport udp(실험 기능, 팀 ICD 확장 제안)를 주면 DATA를 UDP로 받는다. 명령은 늘 TCP다.
--preset board를 주면 주소, 샘플률, 대역폭, 0 dBFS 기준의 기본값이 보드에 맞는 값이 된다(PRESETS).
"""
import argparse
import json
import sys
import time

from . import client as icd
from . import report
from . import view

# --preset이 정하는 기본값. 옵션(--host, --fs, --bw, --full-scale)을 따로 주면 그 값이 쓰인다.
# sg: PC의 SG(가상 보드). 이 표시기가 처음부터 쓰던 기본값.
# board: 팀 7020-SDR 보드. 주소는 팀 문서의 보드 주소, 샘플률은 팀 펌웨어 소스가 받는 가장 낮은 값,
#   0 dBFS 기준은 12비트 샘플(−2048…2047)이라는 가정이다. 보드에서 확인한 값이 아니다(작업 261205-board-rx ADR-02).
PRESET_NAMES = ("sg", "board")
PRESETS = {
    "sg": dict(host="192.168.55.100", fs=1000000, bw=1000000, full_scale=32767.0),
    "board": dict(host="192.168.10.2", fs=2560000, bw=2000000, full_scale=2048.0),
}


def _preset_help(key, text):
    def show(value):
        return "{:g}".format(value) if isinstance(value, float) else str(value)   # 32767.0 -> 32767
    return "{}. 기본: {}".format(text, ", ".join("{} {}".format(name, show(PRESETS[name][key]))
                                              for name in PRESET_NAMES))


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m iqviewer", description="SDR ICD v1.0 IQ 표시기")
    p.add_argument("--preset", choices=PRESET_NAMES, default="sg",
                   help="주소, 샘플률, 대역폭, 0 dBFS 기준의 기본값 묶음. sg: PC의 SG, board: 7020-SDR 보드")
    p.add_argument("--host", default=None, help=_preset_help("host", "보드(가상 보드)의 주소"))
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--transport", choices=icd.TRANSPORTS, default="tcp",
                   help="DATA를 받는 방법. udp는 실험 기능(팀에 제안한 ICD 확장). 명령과 ACK는 늘 TCP")
    p.add_argument("--fc", type=int, default=915000000, help="중심 주파수(Hz)")
    p.add_argument("--fs", type=int, default=None, help=_preset_help("fs", "샘플률(Hz)"))
    p.add_argument("--bw", type=int, default=None, help=_preset_help("bw", "RF 대역폭(Hz)"))
    p.add_argument("--ch-mask", type=int, default=1, choices=(1, 2, 3), help="1=RX1, 2=RX2, 3=둘 다")
    p.add_argument("--show-ch", type=int, default=None, choices=(1, 2), help="그릴 채널(1=RX1, 2=RX2). 기본은 받는 첫 채널")
    p.add_argument("--gain-mode", type=int, default=0, choices=(0, 1, 2))
    p.add_argument("--gain-db", type=int, default=0)
    p.add_argument("--pkt-samples", type=int, default=None,
                   help="DATA 하나의 채널당 샘플 수. 기본: TCP 4096, UDP 한도(1채널 360, 2채널 180)")
    p.add_argument("--full-scale", type=float, default=None, help=_preset_help("full_scale", "0 dBFS로 볼 int16 값"))
    p.add_argument("--nfft", "--fft", dest="nfft", type=int, default=4096,
                   help="FFT 크기(2의 거듭제곱). 창의 목록은 1024, 2048, 4096")
    p.add_argument("--navg", type=int, default=8, help="스펙트럼 평균 횟수")
    p.add_argument("--time-samples", type=int, default=2048, help="시간 파형에 그릴 샘플 수(256–16384)")
    p.add_argument("--graphs", default=",".join(view.DEFAULT_GRAPHS),
                   help="처음에 켤 그래프(쉼표로 구분): {}. 빈 값이면 모두 끔".format(", ".join(view.GRAPH_ORDER)))
    p.add_argument("--symbol-rate", default="",
                   help="신호 정보: 심볼률(정수 sym/s). 비우면 없음(성상도는 받은 IQ, 눈 다이어그램은 안내 글)")
    p.add_argument("--rolloff", default="0.35", help="신호 정보: 정합 필터의 롤오프(0.1–1.0, 0.01 간격)")
    p.add_argument("--timing", default="0", help="신호 정보: 타이밍 오프셋(샘플, 0–sps-1)")
    p.add_argument("--wf-min", default="-100", help="워터폴 색 범위의 최소(dBFS, -150–+10)")
    p.add_argument("--wf-max", default="0", help="워터폴 색 범위의 최대(dBFS, -150–+10, 최소보다 큼)")
    p.add_argument("--start", action="store_true", help="창이 뜨자마자 수신을 시작한다")
    p.add_argument("--quiet", action="store_true", help="창에서 1초마다 상태 줄을 출력하지 않는다")
    p.add_argument("--no-gui", action="store_true", help="창 없이 받기만 한다(측정용)")
    p.add_argument("--duration", type=float, default=0.0, help="이 시간(초) 뒤에 끝낸다. 0이면 끌 때까지")
    p.add_argument("--screenshot", default="", help="창을 닫을 때 화면을 이 파일(PNG)로 저장한다")
    args = p.parse_args(argv)
    for key, value in PRESETS[args.preset].items():      # 따로 주지 않은 옵션만 프리셋의 값으로 채운다
        if getattr(args, key) is None:
            setattr(args, key, value)
    args.pkt_samples_given = args.pkt_samples is not None
    if args.pkt_samples is None:
        args.pkt_samples = 4096 if args.transport == "tcp" else icd.udp_pkt_limit(args.ch_mask)
    if args.pkt_samples < 1:
        p.error("--pkt-samples는 1 이상이어야 합니다")
    if args.full_scale <= 0:
        p.error("--full-scale은 0보다 커야 합니다")
    if args.nfft < 8 or args.nfft & (args.nfft - 1):
        p.error("--nfft는 8 이상의 2의 거듭제곱이어야 합니다")
    if not view.NAVG_RANGE[0] <= args.navg <= view.NAVG_RANGE[1]:
        p.error("--navg는 {}–{}이어야 합니다".format(*view.NAVG_RANGE))
    if not view.TIME_SAMPLES_RANGE[0] <= args.time_samples <= view.TIME_SAMPLES_RANGE[1]:
        p.error("--time-samples는 {}–{}이어야 합니다".format(*view.TIME_SAMPLES_RANGE))
    args.graphs = [name.strip() for name in args.graphs.split(",") if name.strip()]
    unknown = [name for name in args.graphs if name not in view.GRAPH_TITLES]
    if unknown:
        p.error("--graphs에 알 수 없는 그래프: {}".format(", ".join(unknown)))
    # 신호 정보와 워터폴 색 범위는 창의 입력 칸과 같은 함수로 검사한다(p.error는 여기서 끝낸다).
    try:
        args.symbol_rate = view.parse_symbol_rate(args.symbol_rate)
    except ValueError as error:
        p.error("--symbol-rate: {}".format(error))
    try:
        args.rolloff = view.parse_rolloff(args.rolloff)
    except ValueError as error:
        p.error("--rolloff: {}".format(error))
    try:
        args.timing = view.parse_timing(args.timing, view.sps_of(args.fs, args.symbol_rate))
    except ValueError as error:
        p.error("--timing: {}".format(error))
    try:
        args.wf_min, args.wf_max = view.parse_wf_range(args.wf_min, args.wf_max)
    except ValueError as error:
        p.error("--wf-min, --wf-max: {}".format(error))
    problem = icd.check_config(config_of(args))
    if problem:
        p.error(problem)
    if icd.check_transport(config_of(args), args.transport):
        p.error("--pkt-samples: {}: {}".format(icd.UDP_LIMIT_TEXT, args.pkt_samples))
    channels = [i + 1 for i in range(2) if args.ch_mask & (1 << i)]
    if args.show_ch is None:
        args.show_ch = channels[0]
    if args.show_ch not in channels:
        p.error("--show-ch {}는 --ch-mask {}에 없는 채널입니다".format(args.show_ch, args.ch_mask))
    args.show_index = channels.index(args.show_ch)
    args.channels = channels
    return args


def config_of(args):
    return dict(fc_hz=args.fc, fs_hz=args.fs, bw_hz=args.bw, ch_mask=args.ch_mask,
                gain_mode=args.gain_mode, gain_db=args.gain_db, pkt_samples=args.pkt_samples)


def make_client(args):
    return icd.IcdClient(args.host, args.port, config_of(args), transport=args.transport)


def run_headless(args, client):
    meter = icd.RateMeter()
    meter.update(client.stats())
    began = time.monotonic()
    first_data = last_data = None        # 처음과 마지막으로 샘플 수가 늘어난 시각과 그때의 누적 값
    try:
        while True:
            time.sleep(1.0)
            stats = client.stats()
            rate, byte_rate = meter.update(stats)
            if stats["samples"] > 0:
                if first_data is None:
                    first_data = stats
                last_data = stats
            print(report.status_line(stats, rate, byte_rate))
            sys.stdout.flush()
            if args.duration > 0 and time.monotonic() - began >= args.duration:
                break
            if not client.running():
                break
    except KeyboardInterrupt:
        pass
    extra = {}
    if first_data is not None and last_data["time"] > first_data["time"]:
        # 첫 1초를 뺀 구간의 평균. 접속과 설정에 걸린 시간이 섞이지 않는다.
        span = last_data["time"] - first_data["time"]
        extra["avg_samples_per_s"] = round((last_data["samples"] - first_data["samples"]) / span, 1)
        extra["avg_mb_per_s"] = round((last_data["bytes"] - first_data["bytes"]) / span / 1e6, 3)
        extra["avg_span_s"] = round(span, 3)
    return report.finish(report.summarize(args, client, time.monotonic() - began, extra), client)


def main(argv=None):
    args = parse_args(argv)
    if args.no_gui:
        client = make_client(args)
        client.start()
        summary = run_headless(args, client)
    else:
        from . import window   # PyQt5와 pyqtgraph는 창을 쓸 때만 불러온다
        summary = window.run(args)
    print("SUMMARY " + json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return exit_code(summary)


def exit_code(summary):
    """끝낸 값: 2 보드가 설정을 거부, 4 보드가 장애로 전송을 끝냄, 3 샘플을 하나도 받지 못함, 0 그 밖.

    위에서부터 본다. 샘플을 받기 전에 장애로 끝났어도 4다(작업 261205-board-rx FR-13).
    """
    if summary["state"] == icd.REJECTED:
        return 2
    if summary.get("board_fault_status", 0) != 0:
        return 4
    if summary["samples_per_ch"] == 0:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
