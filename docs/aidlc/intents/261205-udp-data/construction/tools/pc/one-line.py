# 회차 하나의 요약 한 줄(진행 확인용). 사용: one-line.py <output 폴더> <이름>
import io, json, os, sys

out, name = sys.argv[1], sys.argv[2]


def read(p):
    return io.open(os.path.join(out, p), encoding="utf-8", errors="replace").read()


try:
    txt = read(name + ".log")
    s = json.loads(txt[txt.rindex("SUMMARY ") + 8:].strip().split("\n")[0])
    b = read(name + ".snmp-before").strip().split("\n")[-1].split()
    a = read(name + ".snmp-after").strip().split("\n")[-1].split()
    rcv = int(a[5]) - int(b[5])
    sg = "sg?"
    try:
        j = json.load(io.open(os.path.join(out, "sg-" + name + ".json"), encoding="utf-8-sig"))
        ends = [n for n in j["Notes"] if u"전송 끝" in n]
        sg = ends[-1] if ends else "sg: 전송 끝 줄 없음"
    except Exception as e:
        sg = "sg 통계 없음(%s)" % e
    print("%s %s exit %s %s el %.0f lost_dg %s skipped %s lost_samples %s rcvbuf_drop %d fps_med %s late_med %s p95 %s max %s cpu_s %s | %s" % (
        read(name + ".finished").strip()[11:19], name, read(name + ".exit").strip(), s.get("transport"), s.get("elapsed_s"),
        s.get("udp_lost"), s.get("udp_skipped"), s.get("lost_samples"), rcv, s.get("fps_median"),
        s.get("late_median_ms"), s.get("late_p95_ms"), s.get("late_max_ms"), s.get("cpu_s"), sg))
except Exception as e:
    print("%s 요약 실패: %s" % (name, e))
