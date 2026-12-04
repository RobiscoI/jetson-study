"""상태 줄과 끝날 때의 요약. 화면이 있는 실행과 없는 실행이 함께 쓴다."""
from . import dsp
from . import view


def status_line(stats, rate, byte_rate=None):
    text = "{} | {:,.0f} 샘플/s".format(stats["state"], rate)
    if byte_rate is not None:
        text += " | {:.2f} MB/s".format(byte_rate / 1e6)
    text += " | 손실 {} | 순서 오류 {} | 미확인 구간 {} | 형식 오류 {} | 접속 {}회".format(
        stats["lost_samples"], stats["order_errors"], stats.get("unverified_gaps", 0),
        stats["format_errors"], stats["connects"])
    if stats.get("idle_s", 0.0) >= view.IDLE_NOTICE_S:
        text += " | 응답 없음 {:.0f}초".format(stats["idle_s"])
    if stats["detail"]:
        text += " | " + stats["detail"]
    return text


def summarize(args, client, elapsed, extra=None):
    """끝날 때 한 줄로 출력하는 요약(dict). 측정 기록에 그대로 옮길 수 있다.

    수신 설정은 마지막 클라이언트가 보낸 값이다(화면에서 바꿨으면 바꾼 값). 창에서 한 번도
    시작하지 않았으면(client가 None) 실행 옵션의 값과 "정지"를 적는다.
    """
    if client is None:
        summary = {"state": "정지", "detail": "시작하지 않음", "elapsed_s": round(elapsed, 3),
                   "fc_hz": args.fc, "fs_hz": args.fs, "ch_mask": args.ch_mask, "pkt_samples": args.pkt_samples,
                   "samples_per_ch": 0, "bytes": 0, "data_msgs": 0, "lost_samples": 0, "order_errors": 0,
                   "unverified_gaps": 0, "format_errors": 0, "link_errors": 0, "connects": 0, "tones": []}
        summary.update(process_usage())
        summary.update(extra or {})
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
    }
    for index, channel in enumerate(client.channels):
        tone = dsp.find_tone(client.latest(nfft * navg, index), config["fs_hz"], args.full_scale, nfft, navg)
        if tone is not None:
            summary["tones"].append({"rx": channel + 1, "offset_hz": round(tone[0], 1),
                                     "level_dbfs": round(tone[1], 2)})
    summary.update(process_usage())
    summary.update(extra or {})
    return summary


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
    summary["final_state"] = client.stats()["state"]
    summary["stopped_cleanly"] = bool(stopped)
    return summary
