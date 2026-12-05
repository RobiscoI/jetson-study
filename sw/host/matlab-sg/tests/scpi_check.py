"""SG 원격 명령 시험 스크립트 (sg-scpi 설계 3.3 "시험 스크립트", FR-14).

같은 PC에서 MATLAB SG(SgApp(), 원격 명령 기본 127.0.0.1:5025)를 실행해 둔 채 돌린다.
기대값은 구현이 아니라 docs/interface.md의 "SG 원격 명령" 절을 보고 적었다.
Python 3.6 이상의 표준 라이브러리만 쓴다.

  python sw/host/matlab-sg/tests/scpi_check.py [--host 127.0.0.1] [--port 5025] [--output DIR]
      *RST, *CLS -> 설정 명령마다 값을 넣고 질의해 비교 -> 잘못된 명령과 범위 밖 값마다 SYST:ERR?의 번호와
      설정이 그대로인지 확인 -> 공통 명령 -> 마지막에 *RST. 결과 표(구분, 보낸 것, 기대, 받은 답, 판정)를
      출력하고, DIR이 있으면 DIR/scpi_check.tsv로도 남긴다. 실패가 있으면 종료 코드 1.

  python sw/host/matlab-sg/tests/scpi_check.py --opc 200 [--output DIR]
      *OPC?를 200번 보내 답이 오기까지의 시간을 잰다(설계의 측정 S1). 설정은 바꾸지 않는다. 첫 번(준비 실행)을
      빼고 횟수, 중앙값, 95번째 백분위수(가장 가까운 순위), 최댓값을 출력하고, DIR이 있으면 DIR/opc_times.tsv로도
      남긴다.

이 스크립트는 SG의 설정을 바꾸고 끝에 *RST로 기본값(RF 꺼짐)으로 되돌린다. 표시기로 전송 중이면 신호가 바뀐다.
"""
import argparse
import os
import socket
import sys
import time

NO_ERROR = '0,"No error"'
IDN = "jetson-study,MATLAB SG,0,1.0"

# docs/interface.md "명령 목록"의 기본값(*RST)
DEFAULTS = [
    ("OUTP?", "0"), ("FUNC?", "CW"), ("FREQ?", "915100000"), ("POW?", "-10.0"), ("DM:FORM?", "QPSK"),
    ("DM:SRAT?", "100000"), ("DM:FILT:ALPH?", "0.35"), ("AM?", "50"), ("AM:INT:FREQ?", "1000"),
    ("FM:INT:FREQ?", "1000"), ("FM?", "5000"), ("AWGN:STAT?", "0"), ("AWGN:SNR?", "20.0"),
]

# 설정 명령마다 (명령, [(넣는 값, 질의의 답)], 질의). 최소, 최대, 그 사이 값과 단위, 반올림(명령 목록과 "명령 해석")
SETTINGS = [
    ("OUTP", [("ON", "1"), ("OFF", "0"), ("1", "1"), ("0", "0")], "OUTP?"),
    ("FUNC", [("DM", "DM"), ("AM", "AM"), ("FM", "FM"), ("NOIS", "NOIS"), ("NOISE", "NOIS"), ("CW", "CW")], "FUNC?"),
    ("FREQ", [("70000000", "70000000"), ("6 GHZ", "6000000000"), ("915.2MHZ", "915200000"),
              ("4129.906722 MHZ", "4129906722"), ("2400000 KHZ", "2400000000"), ("1e9 HZ", "1000000000")], "FREQ?"),
    ("POW", [("-90", "-90.0"), ("0", "0.0"), ("-10.04", "-10.0"), ("-0.04", "0.0"), ("-20.5", "-20.5")], "POW?"),
    ("DM:FORM", [("BPSK", "BPSK"), ("QPSK", "QPSK"), ("PSK8", "PSK8"), ("QAM16", "QAM16"), ("QAM64", "QAM64")],
     "DM:FORM?"),
    ("DM:SRAT", [("1000", "1000"), ("1 MHZ", "1000000"), ("250 KHZ", "250000")], "DM:SRAT?"),
    ("DM:FILT:ALPH", [("0.1", "0.10"), ("1", "1.00"), ("0.354", "0.35")], "DM:FILT:ALPH?"),
    ("AM", [("0", "0"), ("100 PCT", "100"), ("50.4", "50")], "AM?"),
    ("AM:INT:FREQ", [("1", "1"), ("100 KHZ", "100000"), ("2500", "2500")], "AM:INT:FREQ?"),
    ("FM:INT:FREQ", [("1", "1"), ("100000", "100000"), ("1.5 KHZ", "1500")], "FM:INT:FREQ?"),
    ("FM", [("1", "1"), ("100 KHZ", "100000"), ("5000", "5000")], "FM?"),
    ("AWGN:STAT", [("ON", "1"), ("OFF", "0"), ("1", "1")], "AWGN:STAT?"),
    ("AWGN:SNR", [("-20", "-20.0"), ("60 DB", "60.0"), ("12.34", "12.3")], "AWGN:SNR?"),
]

# 같은 명령의 다른 이름(짧은 꼴, 긴 꼴, 대소문자, 생략할 수 있는 마디, 머리 앞의 :)
FORMS = [
    (":SOURCE:FREQUENCY:CW 915.3 MHZ", "freq?", "915300000"),
    ("sour:freq 915.4mhz", "SOURCE:FREQUENCY:CW?", "915400000"),
    ("SOUR:POW:LEV:IMM:AMPL -12.5", "POWER:LEVEL:IMMEDIATE:AMPLITUDE?", "-12.5"),
    ("OUTPUT:STATE ON", "OUTP:STAT?", "1"),
    ("output off", "OUTPUT?", "0"),
    ("SOUR:FUNC:SHAP AM", "FUNCTION:SHAPE?", "AM"),
    ("SOURCE:AM:DEPTH 40", "AM:DEPT?", "40"),
    ("FM:DEVIATION 3000", "SOUR:FM:DEV?", "3000"),
    ("DM:FORMAT QAM16", "dm:form?", "QAM16"),
    ("DM:SRATE 2000", "SOURCE:DM:SRATE?", "2000"),
    ("DM:FILTER:ALPHA 0.5", "DM:FILT:ALPH?", "0.50"),
    ("AM:INTERNAL:FREQUENCY 1234", "FM:INTERNAL:FREQUENCY?", "1234"),
    ("AWGN:STATE 0", "AWGN:STAT?", "0"),
    ("AWGN:SNRATIO 3", "SOURCE:AWGN:SNRATIO?", "3.0"),
]

# 오류 번호마다 (보낼 것, 번호, 그대로인지 볼 질의). 보낼 것이 bytes이면 그대로 보낸다(LF는 붙임)
ERRORS = [
    (b"FREQ\xff 1e9", -101, "FREQ?"),
    ("FREQ::CW 1e9", -102, "FREQ?"),
    ("FREQ?:CW", -102, "FREQ?"),
    ("FREQ ABC", -104, "FREQ?"),
    ("FREQ MAX", -104, "FREQ?"),
    ('FREQ "1e9"', -104, "FREQ?"),
    ("FREQ #H10", -104, "FREQ?"),
    ("FUNC 1", -104, "FUNC?"),
    ("FREQ 1e9,2e9", -108, "FREQ?"),
    ("FREQ? 1", -108, "FREQ?"),
    ("*RST 1", -108, "FREQ?"),
    ("FREQ", -109, "FREQ?"),
    ("OUTP", -109, "OUTP?"),
    ("FREQU 1e9", -113, "FREQ?"),
    ("SOUR1:FREQ 1e9", -113, "FREQ?"),
    ("BAD", -113, "FREQ?"),
    ("*RST?", -113, "FREQ?"),
    ("*IDN", -113, "FREQ?"),
    ("SYST:ERR", -113, "FREQ?"),
    ("FREQ 1 DBM", -131, "FREQ?"),
    ("AM 50 HZ", -131, "AM?"),
    ("POW -10 DBM", -138, "POW?"),
    ("OUTP 1 HZ", -138, "OUTP?"),
    ("FUNC SQU", -141, "FUNC?"),
    ("DM:FORM QAM256", -141, "DM:FORM?"),
    ("OUTP YES", -141, "OUTP?"),
    ("FREQ 1e12", -222, "FREQ?"),
    ("FREQ 69999999", -222, "FREQ?"),
    ("FREQ 915.0000005 MHZ", -222, "FREQ?"),
    ("POW 0.1", -222, "POW?"),
    ("POW -90.1", -222, "POW?"),
    ("DM:SRAT 999", -222, "DM:SRAT?"),
    ("DM:SRAT 1000.5", -222, "DM:SRAT?"),
    ("DM:FILT:ALPH 1.01", -222, "DM:FILT:ALPH?"),
    ("AM 101", -222, "AM?"),
    ("AM:INT:FREQ 0", -222, "AM:INT:FREQ?"),
    ("FM 100001", -222, "FM?"),
    ("AWGN:SNR 60.1", -222, "AWGN:SNR?"),
    ("OUTP 2", -224, "OUTP?"),
    ("AWGN:STAT -1", -224, "AWGN:STAT?"),
]

# 설명 글까지 맞대는 것(docs/interface.md "오류"의 예)
DESCRIPTIONS = [
    ("FREQ 1e12", '-222,"Data out of range;FREQ 1e12: 70000000 to 6000000000 Hz, integer"'),
    ("FREQU 1e9", '-113,"Undefined header;FREQU 1e9"'),
    (b"FREQ\xff 1e9", '-101,"Invalid character;FREQ? 1e9: code 0xFF at column 5"'),
]


class Client:
    """SCPI 소켓 방식 클라이언트: 한 줄을 LF로 끝내 보내고, 답 한 줄을 LF까지 읽는다."""

    def __init__(self, host, port, timeout):
        self.timeout = timeout
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.pending = b""
        self.non_ascii = 0          # 받은 답에서 0x20-0x7E가 아닌 글자 수(LF 빼고)

    def close(self):
        self.sock.close()

    def write(self, line):
        data = line if isinstance(line, bytes) else line.encode("ascii")
        self.sock.sendall(data + b"\n")

    def read(self, timeout=None):
        """답 한 줄(LF 뺌). timeout 안에 오지 않으면 None."""
        deadline = time.perf_counter() + (self.timeout if timeout is None else timeout)
        while b"\n" not in self.pending:
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                return None
            self.sock.settimeout(remaining)
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                return None
            if not chunk:
                raise ConnectionError("SG가 연결을 닫았습니다")
            self.pending += chunk
        line, _, self.pending = self.pending.partition(b"\n")
        self.non_ascii += sum(1 for b in line if b < 0x20 or b > 0x7E)
        return line.decode("ascii", errors="replace")

    def query(self, line, timeout=None):
        self.write(line)
        return self.read(timeout)


class Report:
    def __init__(self):
        self.rows = []

    def add(self, group, sent, expected, got, ok):
        if isinstance(sent, bytes):
            sent = sent.decode("ascii", errors="backslashreplace")
        verdict = "통과" if ok is True else ("실패" if ok is False else ok)
        self.rows.append((group, sent, expected, "(답 없음)" if got is None else got, verdict))
        if ok is False:
            print("실패: [{}] {} -> {} (기대 {})".format(group, sent, got, expected), flush=True)
        return ok

    def check(self, group, sent, expected, got):
        return self.add(group, sent, expected, got, got == expected)

    @property
    def failed(self):
        return sum(1 for r in self.rows if r[4] == "실패")

    def write(self, path):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("번호\t구분\t보낸 것\t기대\t받은 답\t판정\n")
            for k, row in enumerate(self.rows, 1):
                f.write("{}\t{}\n".format(k, "\t".join(c.replace("\t", " ") for c in row)))


def run_checks(c, report):
    # 시작: 기본값, 빈 대기열
    report.check("시작", "*RST;*CLS;SYST:ERR?", NO_ERROR, c.query("*RST;*CLS;SYST:ERR?"))
    idn = c.query("*IDN?")
    report.check("공통", "*IDN?", IDN, idn)
    report.add("공통", "*IDN? 칸 수", "4", str(len(idn.split(","))) if idn else None,
               bool(idn) and len(idn.split(",")) == 4)

    # 설정 뒤 질의
    for command, values, query in SETTINGS:
        for value, answer in values:
            c.write("{} {}".format(command, value))
            report.check("설정", "{} {} ; {}".format(command, value, query), answer, c.query(query))
        report.check("설정", command + " 뒤 SYST:ERR?", NO_ERROR, c.query("SYST:ERR?"))
    # AM과 FM의 변조 주파수는 같은 설정
    c.write("AM:INT:FREQ 2500")
    report.check("설정", "AM:INT:FREQ 2500 ; FM:INT:FREQ?", "2500", c.query("FM:INT:FREQ?"))
    c.write("FM:INT:FREQ 700")
    report.check("설정", "FM:INT:FREQ 700 ; AM:INT:FREQ?", "700", c.query("AM:INT:FREQ?"))

    # 이름 규칙
    for setting, query, answer in FORMS:
        c.write(setting)
        report.check("이름", "{} ; {}".format(setting, query), answer, c.query(query))
    report.check("이름", "SYST:ERR?", NO_ERROR, c.query("SYSTEM:ERROR:NEXT?"))

    # 오류 번호: 답이 없고, SYST:ERR?가 그 번호이고, 설정이 그대로다
    c.write("*RST")
    for sent, code, query in ERRORS:
        before = c.query(query)
        c.write(sent)
        error = c.query("SYST:ERR?")
        ok = error is not None and error.startswith("{},\"".format(code))
        report.add("오류", sent, "{},\"...\"".format(code), error, ok)
        report.check("오류", "  뒤 " + query + "(그대로)", before, c.query(query))
        report.check("오류", "  뒤 SYST:ERR?(하나만)", NO_ERROR, c.query("SYST:ERR?"))
    for sent, expected in DESCRIPTIONS:
        c.write(sent)
        report.check("오류 설명", sent, expected, c.query("SYST:ERR?"))
    report.add("오류", "-200", "밖에서 일으킬 수 없음", "-", "해당 없음(MATLAB 시험에서 확인)")

    # 대기열: 11개 -> 10번째로 꺼낸 것이 -350, 그다음은 오류 없음. *CLS가 비움
    for k in range(11):
        c.write("BAD{}".format(k + 1))
    popped = [c.query("SYST:ERR?") for _ in range(11)]
    for k in range(9):
        report.check("대기열", "BAD x11 ; SYST:ERR? {}번째".format(k + 1),
                     '-113,"Undefined header;BAD{}"'.format(k + 1), popped[k])
    report.check("대기열", "SYST:ERR? 10번째", '-350,"Queue overflow"', popped[9])
    report.check("대기열", "SYST:ERR? 11번째", NO_ERROR, popped[10])
    c.write("BAD;BAD;BAD")
    c.write("BAD")
    c.write("*CLS")
    report.check("대기열", "BAD x2 ; *CLS ; SYST:ERR?", NO_ERROR, c.query("SYST:ERR?"))

    # 한 줄의 여러 명령
    c.write("FREQ 1e9;POW -20")
    report.check("여러 명령", "FREQ 1e9;POW -20 ; FREQ?;POW?", "1000000000;-20.0", c.query("FREQ?;POW?"))
    c.write("FREQ 1e12;OUTP ON")
    report.check("여러 명령", "FREQ 1e12;OUTP ON ; OUTP?", "0", c.query("OUTP?"))
    report.check("여러 명령", "  뒤 SYST:ERR?", '-222,"Data out of range;FREQ 1e12: 70000000 to 6000000000 Hz, integer"',
                 c.query("SYST:ERR?"))
    report.check("여러 명령", "FREQ?;BAD;POW?", "1000000000", c.query("FREQ?;BAD;POW?"))
    report.check("여러 명령", "  뒤 SYST:ERR?;SYST:ERR?", '-113,"Undefined header;BAD";' + NO_ERROR,
                 c.query("SYST:ERR?;SYST:ERR?"))
    c.write("FREQ 2e9;")
    report.check("여러 명령", "FREQ 2e9; ; FREQ?", "2000000000", c.query("FREQ?"))
    report.check("여러 명령", "  뒤 SYST:ERR?", '-102,"Syntax error;empty command"', c.query("SYST:ERR?"))

    # 줄과 문자: CR LF, 탭, 빈 줄, 긴 줄
    c.write(b"FREQ 915.6 MHZ\r")
    report.check("줄", "FREQ 915.6 MHZ<CR><LF> ; FREQ?", "915600000", c.query("FREQ?"))
    c.write(b"\tFREQ\t915.7\tMHZ\t")
    c.write(b"")
    c.write(b"   ")
    report.check("줄", "<TAB>FREQ<TAB>915.7<TAB>MHZ, 빈 줄 ; FREQ?", "915700000", c.query("FREQ?"))
    report.check("줄", "  뒤 SYST:ERR?", NO_ERROR, c.query("SYST:ERR?"))
    c.write(b"OUTP ON;" + b"A" * 1492)          # LF를 빼고 1500바이트
    report.check("줄", "1500바이트 줄(OUTP ON;AAA...) ; OUTP?", "0", c.query("OUTP?"))
    error = c.query("SYST:ERR?")
    report.add("줄", "  뒤 SYST:ERR?", "-363,\"...\"", error, error is not None and error.startswith("-363,\""))
    ok1024 = b"*OPC?" + b" " * 1019             # 1024바이트 줄은 받는다
    report.check("줄", "1024바이트 줄(*OPC? + 공백)", "1", c.query(ok1024))

    # 공통 명령
    report.check("공통", "*OPC?", "1", c.query("*OPC?"))
    c.write("*WAI")
    report.check("공통", "*WAI ; SYST:ERR?", NO_ERROR, c.query("SYST:ERR?"))
    c.write("OUTP ON;FUNC FM;FREQ 2e9;POW -30;DM:FORM BPSK;DM:SRAT 5000;DM:FILT:ALPH 0.5;AM 10;AM:INT:FREQ 50;"
            "FM 100;AWGN:STAT ON;AWGN:SNR 3")
    c.write("BAD")
    c.write("*RST")
    for query, answer in DEFAULTS:
        report.check("공통", "*RST ; " + query, answer, c.query(query))
    report.check("공통", "*RST 뒤 SYST:ERR?(대기열은 그대로)", '-113,"Undefined header;BAD"', c.query("SYST:ERR?"))


def run_reconnect(args, report):
    """새 연결은 빈 오류 대기열로 시작한다."""
    c = Client(args.host, args.port, args.timeout)
    c.write("BAD")
    report.check("연결", "BAD ; *OPC?", "1", c.query("*OPC?"))
    c.close()
    time.sleep(0.2)
    c = Client(args.host, args.port, args.timeout)
    report.check("연결", "다시 접속 ; SYST:ERR?", NO_ERROR, c.query("SYST:ERR?"))
    return c


def check(args):
    report = Report()
    c = Client(args.host, args.port, args.timeout)
    try:
        run_checks(c, report)
        c.close()
        c = run_reconnect(args, report)
        c.write("*RST")
        report.check("끝", "*RST ; *OPC?", "1", c.query("*OPC?"))
        report.add("답의 글자", "모든 답", "0x20-0x7E만", "그 밖 {}자".format(c.non_ascii), c.non_ascii == 0)
    finally:
        c.close()
    rows = report.rows
    width = max(len(r[1]) for r in rows)
    for k, r in enumerate(rows, 1):
        print("{:3d} {:6s} {:{w}s} -> {} [{}]".format(k, r[0], r[1][:width], r[3], r[4], w=min(width, 50)))
    passed = sum(1 for r in rows if r[4] == "통과")
    other = len(rows) - passed - report.failed
    print("합계 {}: 통과 {}, 실패 {}, 해당 없음 {}".format(len(rows), passed, report.failed, other))
    if args.output:
        os.makedirs(args.output, exist_ok=True)
        report.write(os.path.join(args.output, "scpi_check.tsv"))
    return 1 if report.failed else 0


def percentile_nearest(sorted_values, p):
    """가장 가까운 순위의 p번째 백분위수."""
    rank = max(1, -(-len(sorted_values) * p // 100))
    return sorted_values[int(rank) - 1]


def opc_timing(args):
    c = Client(args.host, args.port, args.timeout)
    times, bad = [], 0
    try:
        for _ in range(args.opc):
            began = time.perf_counter()
            answer = c.query("*OPC?")
            times.append(time.perf_counter() - began)
            bad += answer != "1"
    finally:
        c.close()
    rest = sorted(times[1:])
    n = len(rest)
    median = (rest[(n - 1) // 2] + rest[n // 2]) / 2
    print("*OPC? {}번(첫 번 {:.4f} s 뺌): 중앙값 {:.4f} s, 95번째 백분위수 {:.4f} s, 최대 {:.4f} s, 최소 {:.4f} s. "
          "답이 1이 아님 {}번".format(n, times[0], median, percentile_nearest(rest, 95), rest[-1], rest[0], bad))
    if args.output:
        os.makedirs(args.output, exist_ok=True)
        with open(os.path.join(args.output, "opc_times.tsv"), "w", encoding="utf-8", newline="\n") as f:
            f.write("번호\t초\n")
            for k, t in enumerate(times, 1):
                f.write("{}\t{:.6f}\n".format(k, t))
    return 1 if bad else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5025)
    parser.add_argument("--timeout", type=float, default=2.0, help="답 한 줄을 기다리는 초")
    parser.add_argument("--output", default="", help="결과 표를 남길 폴더(예: output/pc-run-scpi02)")
    parser.add_argument("--opc", type=int, default=0, help="*OPC? 응답 시간만 잰다(횟수, 2 이상)")
    args = parser.parse_args()
    if args.opc:
        if args.opc < 2:
            parser.error("--opc는 2 이상")
        return opc_timing(args)
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
