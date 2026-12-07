"""상태 줄과 끝날 때의 요약. 화면이 있는 실행과 없는 실행이 함께 쓴다."""
from . import dsp
from . import view

# 요약에 늘 넣는 UDP 모드의 키와 값이 없을 때의 값(작업 261205 FR-22). TCP 모드와 시작하지 않은 실행에도 넣는다.
UDP_SUMMARY_DEFAULTS = (("transport", "-"), ("transport_note", ""), ("udp_port", 0), ("udp_rcvbuf_req", 0),
                        ("udp_rcvbuf", 0), ("udp_lost", 0), ("udp_late", 0), ("udp_skipped", 0),
                        ("udp_after_stop", 0), ("udp_last_error", ""))
LATENESS_SUMMARY_DEFAULTS = (("late_count", 0), ("late_median_ms", None), ("late_p95_ms", None),
                             ("late_max_ms", None), ("late_below", 0), ("late_above", 0))


def status_line(stats, rate, byte_rate=None):
    text = "{} | {:,.0f} 샘플/s".format(stats["state"], rate)
    if byte_rate is not None:
        text += " | {:.2f} MB/s".format(byte_rate / 1e6)
    text += " | 손실 {} | 순서 오류 {} | 미확인 구간 {} | 형식 오류 {} | 접속 {}회".format(
        stats["lost_samples"], stats["order_errors"], stats.get("unverified_gaps", 0),
        stats["format_errors"], stats["connects"])
    text += transport_status(stats)
    if stats.get("late_max_1s_ms") is not None:
        text += " | 늦음 최대 {:.1f} ms".format(stats["late_max_1s_ms"])
    if stats.get("idle_s", 0.0) >= view.IDLE_NOTICE_S:
        text += " | 응답 없음 {:.0f}초".format(stats["idle_s"])
    if stats["detail"]:
        text += " | " + stats["detail"]
    return text


def transport_status(stats):
    """상태 줄의 전송 칸. UDP를 고른 실행에서만 붙인다(TCP를 고르면 이전과 같은 글자)."""
    if stats.get("transport_req") != "UDP":
        return ""
    if stats.get("transport") == "UDP":
        return " | 전송 UDP:{} | 잃은 데이터그램 {} | 늦게 옴·중복 {} | SG 건너뜀 {}".format(
            stats["udp_port"], stats["udp_lost"], stats["udp_late"], stats["udp_skipped"])
    note = stats.get("transport_note", "")
    return " | 전송 {}{}".format(stats.get("transport", "-"), " ({})".format(note) if note else "")


def _udp_summary(stats, client, transport_req):
    out = {"transport_req": stats.get("transport_req", transport_req)}
    for key, default in UDP_SUMMARY_DEFAULTS:
        out[key] = stats.get(key, default)
    late = client.lateness_summary() if hasattr(client, "lateness_summary") else {}
    for key, default in LATENESS_SUMMARY_DEFAULTS:
        out[key] = late.get(key, default)
    return out


def summarize(args, client, elapsed, extra=None):
    """끝날 때 한 줄로 출력하는 요약(dict). 측정 기록에 그대로 옮길 수 있다.

    수신 설정은 마지막 클라이언트가 보낸 값이다(화면에서 바꿨으면 바꾼 값). 창에서 한 번도
    시작하지 않았으면(client가 None) 실행 옵션의 값과 "정지"를 적는다.
    """
    if client is None:
        summary = {"state": "정지", "detail": "시작하지 않음", "elapsed_s": round(elapsed, 3),
                   "fc_hz": args.fc, "fs_hz": args.fs, "ch_mask": args.ch_mask, "pkt_samples": args.pkt_samples,
                   "samples_per_ch": 0, "bytes": 0, "data_msgs": 0, "lost_samples": 0, "order_errors": 0,
                   "unverified_gaps": 0, "format_errors": 0, "link_errors": 0, "connects": 0, "tones": [],
                   "board_fault_status": 0}
        summary.update(_udp_summary({}, None, getattr(args, "transport", "tcp").upper()))
        summary.update(process_usage())
        summary.update(extra or {})
        summary.update(_start_options(args, getattr(args, "bw", None)))
        return summary
    stats = client.stats()
    config = client.config
    nfft = (extra or {}).get("nfft", args.nfft)
    navg = (extra or {}).get("navg", args.navg)
    summary = {
        "state": stats["state"], "detail": stats["detail"], "elapsed_s": round(elapsed, 3),
        "fc_hz": config["fc_hz"], "fs_hz": config["fs_hz"], "ch_mask": config["ch_mask"],
        "pkt_samples": config["pkt_samples"],
        "samples_per_ch": stats["samples"], "bytes": stats["bytes"], "data_msgs": stats["data_msgs"],
        "lost_samples": stats["lost_samples"], "order_errors": stats["order_errors"],
        "unverified_gaps": stats["unverified_gaps"], "stream_id": stats["stream_id"],
        "format_errors": stats["format_errors"], "link_errors": stats["link_errors"],
        "connects": stats["connects"], "tones": [],
        # STOP을 보내기 전에 보드가 ACK(STOP, status ≠ 0)으로 끝냈으면 그 status, 아니면 0(FR-13). 요약을 만든
        # 때의 값이다(명령줄은 정지하기 전에 요약을 만든다).
        "board_fault_status": stats.get("board_fault_status", 0),
    }
    summary.update(_udp_summary(stats, client, "TCP"))
    for index, channel in enumerate(client.channels):
        tone = dsp.find_tone(client.latest(nfft * navg, index), config["fs_hz"], args.full_scale, nfft, navg)
        if tone is not None:
            summary["tones"].append({"rx": channel + 1, "offset_hz": round(tone[0], 1),
                                     "level_dbfs": round(tone[1], 2)})
    summary.update(process_usage())
    summary.update(extra or {})
    summary.update(_start_options(args, config.get("bw_hz")))
    return summary


def _start_options(args, bw_hz):
    """요약에 넣는 실행 조건: --preset, 대역폭(마지막으로 보낸 값), 톤 크기를 계산한 0 dBFS 기준(--full-scale)."""
    return {"preset": getattr(args, "preset", "-"), "bw_hz": bw_hz,
            "full_scale": getattr(args, "full_scale", None)}


def process_usage():
    """이 프로세스가 쓴 CPU 시간(초)과 가장 컸던 메모리(MB). 리눅스에서만 구한다."""
    try:
        import resource
    except ImportError:              # Windows에는 resource 모듈이 없다
        return {}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"cpu_s": round(usage.ru_utime + usage.ru_stime, 2),
            "max_rss_mb": round(usage.ru_maxrss / 1024.0, 1)}   # 리눅스의 ru_maxrss는 KB 단위


def finish(summary, client):
    """수신을 끝내고 마지막 상태를 요약에 넣는다."""
    if client is None:
        summary["final_state"] = "정지"
        summary["stopped_cleanly"] = True
        return summary
    stopped = client.stop()
    stats = client.stats()
    summary["final_state"] = stats["state"]
    summary["stopped_cleanly"] = bool(stopped)
    if "udp_after_stop" in summary:
        # 다른 값은 정지 전의 것이지만, 이 셈은 STOP을 보낸 뒤에야 늘어나므로 정지한 뒤의 값을 넣는다.
        summary["udp_after_stop"] = stats.get("udp_after_stop", summary["udp_after_stop"])
    return summary
