"""--preset(보드 조건으로 한 번에 시작)과 보드가 거절할 때의 표시 시험. 작업 261205-board-rx의 viewer-preset.

보드 쪽은 같은 프로세스의 스레드에서 도는 보드 흉내 서버(sw/shared/sdrp/fw_board.py)다. 그 서버는 팀
펌웨어의 소스를 읽고 만든 것이고 보드와 견줘 본 적이 없다. 여기서 통과한 것은 "보드에서 됨"이 아니다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
Python 3.6과 numpy 1.13에서 동작해야 한다. 창 시험(V11)은 PyQt5와 pyqtgraph가 있을 때만 돈다(젯슨).
"""
import contextlib
import io
import json
import os
import socket
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5 import QtWidgets
    import pyqtgraph  # noqa: F401
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from iqviewer import __main__ as cli  # noqa: E402
from iqviewer import client as icd  # noqa: E402
from iqviewer import report  # noqa: E402
from iqviewer import view  # noqa: E402
import sdrp  # noqa: E402
import fw_board  # noqa: E402  (iqviewer.client가 sdrp 폴더를 sys.path에 넣는다)

BOARD_HOST = "192.168.10.2"      # 팀 문서의 보드 주소
BOARD_FS = 2560000               # 팀 펌웨어 소스가 받는 가장 낮은 샘플률
BOARD_BW = 2000000               # viewer-preset 설계 질문 Q2의 답
BOARD_FULL_SCALE = 2048.0        # 12비트 샘플이라는 가정
# --preset board가 보내는 CONFIG Payload 24바이트. ICD v1.0의 표(리틀 엔디언)로 손으로 적은 값이다:
# fc_hz 915,000,000(u64) | fs_hz 2,560,000(u32) | bw_hz 2,000,000(u32) | ch_mask 1 | gain_mode 0 | gain_db 0(i16)
# | pkt_samples 4096(u32)
BOARD_CONFIG_BYTES = bytes(bytearray.fromhex(
    "C0CA893600000000" "00102700" "80841E00" "01" "00" "0000" "00100000"))


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class BoardThread(object):
    """같은 프로세스의 스레드에서 도는 보드 흉내 서버(fw_board.serve)."""

    def __init__(self, **options):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(4)
        self.port = self.listener.getsockname()[1]
        self.stop = threading.Event()
        self.out, self.err = io.StringIO(), io.StringIO()
        self.thread = threading.Thread(target=fw_board.serve, args=(
            self.listener, fw_board.Options(**options), self.stop, self.out, self.err))
        self.thread.daemon = True
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join(5.0)
        self.listener.close()

    def log(self):
        return self.out.getvalue() + self.err.getvalue()

    def lines(self, prefix):
        return [line for line in self.log().splitlines() if line.startswith(prefix)]


class Enosys38Board(object):
    """CONFIG에 ACK −38로 답하는 가짜 보드. 팀 펌웨어의 동작이 아니다(펌웨어는 모르는 종류의 명령에만 −38).

    표시기가 CONFIG의 답으로 −38을 받았을 때의 표시를 보려고 만든 것이다(설계 질문 Q1 A).
    """

    def __init__(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(4)
        self.port = self.listener.getsockname()[1]
        self.sessions = 0
        self.received = []
        self.failures = []
        self.closing = threading.Event()
        self.listener.settimeout(0.1)        # close()가 기다리지 않게: 리눅스에서는 소켓을 닫아도 accept가 깨지 않는다
        self.thread = threading.Thread(target=self._run)
        self.thread.daemon = True
        self.thread.start()

    def _run(self):
        while not self.closing.is_set():
            try:
                conn, _address = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            self.sessions += 1
            try:
                conn.settimeout(5.0)
                msg_type, _seq, payload = sdrp.recv_msg(conn, 64)
                self.received.append((msg_type, payload))
                conn.sendall(sdrp.pack_msg(sdrp.T_ACK, 0, sdrp.pack_ack(msg_type, sdrp.ST_ENOSYS)))
                while conn.recv(4096):       # 표시기가 닫을 때까지 받은 것을 적는다(START를 보내면 안 된다)
                    self.received.append(("extra", b""))
            except (OSError, EOFError, sdrp.ProtocolError) as error:
                if not isinstance(error, (socket.timeout, ConnectionError)):
                    self.failures.append(repr(error))
            finally:
                conn.close()

    def close(self):
        self.closing.set()
        self.thread.join(5.0)
        self.listener.close()


def board_args(port, *extra):
    """주소만 준 실행(--preset board --host <주소>)에 시험용 포트를 더한 옵션."""
    return cli.parse_args(["--preset", "board", "--host", "127.0.0.1", "--port", str(port)] + list(extra))


def run_main(argv):
    """표시기를 창 없이 실행한다. -> (끝낸 값, SUMMARY의 dict, 출력 전체)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    text = out.getvalue()
    lines = [line for line in text.splitlines() if line.startswith("SUMMARY ")]
    return code, json.loads(lines[-1][len("SUMMARY "):]), text


class PresetArgsTest(unittest.TestCase):
    """V1–V5: 옵션 해석. 네트워크를 쓰지 않는다."""

    def values(self, args):
        return (args.host, args.fs, args.bw, args.full_scale)

    def test_v1_default_is_sg(self):
        args = cli.parse_args([])
        self.assertEqual(args.preset, "sg")
        self.assertEqual(self.values(args), ("192.168.55.100", 1000000, 1000000, 32767.0))
        self.assertEqual((args.transport, args.ch_mask, args.pkt_samples, args.fc), ("tcp", 1, 4096, 915000000))
        self.assertEqual(cli.config_of(args), dict(icd.DEFAULT_CONFIG))      # 지금까지의 기본 설정 그대로

    def test_v2_board(self):
        args = cli.parse_args(["--preset", "board"])
        self.assertEqual(args.preset, "board")
        self.assertEqual(self.values(args), (BOARD_HOST, BOARD_FS, BOARD_BW, BOARD_FULL_SCALE))
        self.assertEqual((args.transport, args.ch_mask, args.pkt_samples, args.port), ("tcp", 1, 4096, 5000))
        self.assertEqual(args.channels, [1])
        self.assertIsNone(fw_board.check_config(cli.config_of(args)))        # 흉내 서버의 펌웨어 범위 안

    def test_v3_board_with_address_only(self):
        args = cli.parse_args(["--preset", "board", "--host", "192.0.2.7"])
        self.assertEqual(self.values(args), ("192.0.2.7", BOARD_FS, BOARD_BW, BOARD_FULL_SCALE))
        config = cli.config_of(args)
        self.assertEqual((config["fs_hz"], config["bw_hz"], config["ch_mask"]), (BOARD_FS, BOARD_BW, 1))
        # 보낼 CONFIG의 바이트가 ICD의 표로 손으로 적은 24바이트와 같다(같은 모듈로 싸고 푼 것이 아닌 확인).
        self.assertEqual(sdrp.pack_config(**config), BOARD_CONFIG_BYTES)
        self.assertEqual(len(BOARD_CONFIG_BYTES), 24)

    def test_v4_given_option_wins(self):
        base = (BOARD_HOST, BOARD_FS, BOARD_BW, BOARD_FULL_SCALE)
        for option, value, index, expected in (("--fs", "5000000", 1, 5000000), ("--bw", "1000000", 2, 1000000),
                                               ("--full-scale", "32767", 3, 32767.0),
                                               ("--host", "192.0.2.7", 0, "192.0.2.7")):
            want = list(base)
            want[index] = expected
            for argv in (["--preset", "board", option, value], [option, value, "--preset", "board"]):
                self.assertEqual(self.values(cli.parse_args(argv)), tuple(want), argv)
        # 프리셋의 값과 같은 값을 따로 줘도 된다. sg에서 따로 준 값도 우선한다.
        self.assertEqual(cli.parse_args(["--preset", "board", "--fs", "1000000"]).fs, 1000000)
        self.assertEqual(self.values(cli.parse_args(["--fs", "2000000", "--bw", "500000"])),
                         ("192.168.55.100", 2000000, 500000, 32767.0))

    def test_v5_sg_and_unknown(self):
        self.assertEqual(vars(cli.parse_args(["--preset", "sg"])), vars(cli.parse_args([])))
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as raised:
                cli.parse_args(["--preset", "usrp"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--preset", err.getvalue())

    def test_presets_have_the_same_keys(self):
        self.assertEqual(sorted(cli.PRESETS), sorted(cli.PRESET_NAMES))
        for name in cli.PRESET_NAMES:
            self.assertEqual(sorted(cli.PRESETS[name]), ["bw", "fs", "full_scale", "host"])

    def test_summary_carries_preset(self):
        for argv, name in (([], "sg"), (["--preset", "board"], "board")):
            summary = report.summarize(cli.parse_args(argv), None, 1.0)
            self.assertEqual(summary["preset"], name)
        summary = report.summarize(cli.parse_args(["--preset", "board", "--full-scale", "1000"]), None, 1.0)
        self.assertEqual((summary["fs_hz"], summary["bw_hz"], summary["full_scale"]), (BOARD_FS, BOARD_BW, 1000.0))


class BoardCase(unittest.TestCase):
    def setUp(self):
        self.board = None
        self.client = None

    def tearDown(self):
        if self.client is not None:
            self.client.stop(timeout=10.0)
        if self.board is not None:
            self.board.close()

    def start(self, args):
        self.client = cli.make_client(args)
        self.client.RECONNECT_S = 0.1
        self.client.start()
        return self.client

    def state(self):
        return self.client.stats()["state"]


class PresetOnFwBoardTest(BoardCase):
    """V6–V10: 보드 흉내 서버(펌웨어 범위)에 붙는다. PC 또는 젯슨 안의 루프백, 합성 입력."""

    def test_v6_board_preset_streams(self):
        self.board = BoardThread()
        code, summary, text = run_main(["--preset", "board", "--host", "127.0.0.1", "--port", str(self.board.port),
                                        "--no-gui", "--duration", "2"])
        self.assertEqual(code, 0, text)
        configs = self.board.lines("ICD_CONFIG ")
        self.assertEqual(len(configs), 1, self.board.log())
        for part in ("fc_hz=915000000 ", "fs_hz=2560000 ", "bw_hz=2000000 ", "ch_mask=1 ", "gain_mode=0 ", "gain_db=0 ",
                     "pkt_samples=4096 ", "status=0 "):
            self.assertIn(part, configs[0] + " ")
        self.assertEqual((summary["preset"], summary["bw_hz"], summary["full_scale"]), ("board", BOARD_BW, 2048.0))
        self.assertEqual((summary["fs_hz"], summary["ch_mask"]), (BOARD_FS, 1))
        self.assertGreater(summary["samples_per_ch"], BOARD_FS)              # 2초에 1초 치보다 많이 받음
        for key in ("lost_samples", "order_errors", "unverified_gaps", "format_errors", "link_errors"):
            self.assertEqual(summary[key], 0, key)
        self.assertEqual(summary["connects"], 1)
        self.assertTrue(summary["stopped_cleanly"])
        self.assertEqual(len(summary["tones"]), 1)
        tone = summary["tones"][0]
        self.assertEqual(tone["rx"], 1)
        self.assertLessEqual(abs(tone["offset_hz"] - BOARD_FS / 16.0), 1000.0, tone)      # +160 kHz
        self.assertLessEqual(abs(tone["level_dbfs"] - (-6.02)), 0.5, tone)                # 1024 / 2048
        boards = [json.loads(line[len("FWBOARD "):]) for line in self.board.lines("FWBOARD ")]
        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["end"], "stop")

    def test_v6_full_scale_decides_the_level(self):
        # 같은 신호를 SG용 기준(32767)으로 보면 24 dB 낮게 읽힌다: 프리셋의 0 dBFS 기준이 실제로 쓰인다.
        self.board = BoardThread()
        args = board_args(self.board.port, "--full-scale", "32767")
        client = self.start(args)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] >= args.nfft * args.navg))
        tone = report.summarize(args, client, 1.0)["tones"][0]
        self.assertLessEqual(abs(tone["level_dbfs"] - (-30.10)), 0.5, tone)

    def test_v7_sg_preset_is_rejected_by_board(self):
        self.board = BoardThread()
        args = cli.parse_args(["--host", "127.0.0.1", "--port", str(self.board.port)])     # sg: 1 MS/s
        client = self.start(args)
        self.assertTrue(wait_until(lambda: self.state() == icd.REJECTED))
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        for part in ("설정을 거부함", "EINVAL", "-22"):
            self.assertIn(part, stats["detail"])
        text = view.state_text(stats)
        self.assertTrue(text.startswith(icd.REJECTED + " | "), text)
        self.assertIn("거부된 설정: 중심 915.000000 MHz, 1 MS/s", text)
        time.sleep(0.4)
        self.assertEqual(client.stats()["connects"], 1)                      # 다시 접속하지 않는다
        self.assertEqual(len(self.board.lines("ICD_CONNECT ")), 1)
        self.assertEqual(self.board.lines("ICD_START "), [])                 # START를 보내지 않았다
        self.assertEqual(stats["samples"], 0)

    def test_v7_exit_code_and_summary(self):
        self.board = BoardThread()
        code, summary, text = run_main(["--host", "127.0.0.1", "--port", str(self.board.port), "--no-gui"])
        self.assertEqual(code, 2, text)
        self.assertEqual((summary["state"], summary["preset"], summary["samples_per_ch"]), (icd.REJECTED, "sg", 0))
        self.assertIn("EINVAL (-22)", summary["detail"])

    def test_v8_start_rejected(self):
        self.board = BoardThread(fail_start=1)
        client = self.start(board_args(self.board.port))
        self.assertTrue(wait_until(lambda: self.state() == icd.REJECTED))
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        # viewer-fault F5(FR-13 (2)): 거절한 명령이 START임을 보인다. 상태 이름은 "설정 거부" 그대로다.
        self.assertEqual(stats["detail"], "보드가 START를 거부함: EIO (-5)")
        self.assertEqual(len(self.board.lines("ICD_CONFIG ")), 1)
        self.assertEqual(self.board.lines("ICD_START "), [])                 # 서버는 거절한 START를 시작 줄로 적지 않는다
        self.assertIn("거부된 설정: 중심 915.000000 MHz, 2.56 MS/s", view.state_text(stats))
        time.sleep(0.4)
        self.assertEqual(client.stats()["connects"], 1)
        self.assertEqual(stats["samples"], 0)

    def test_v9a_udp_request_falls_back_to_tcp(self):
        # 펌웨어에서 −38이 나오는 경우: 모르는 종류의 명령(UDP 확장의 TRANSPORT). 거부가 아니라 TCP로 받는다.
        self.board = BoardThread()
        args = board_args(self.board.port, "--transport", "udp")
        self.assertEqual(args.pkt_samples, 360)
        client = self.start(args)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] > 0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.RECEIVING)
        self.assertEqual((stats["transport_req"], stats["transport"]), ("UDP", "TCP"))
        self.assertIn("38", stats["transport_note"])
        self.assertIn("UDP를 받지 않음", stats["transport_note"])
        line = report.status_line(stats, 0.0)
        self.assertIn("전송 TCP (" + stats["transport_note"] + ")", line)
        self.assertEqual(stats["connects"], 1)
        self.assertTrue(client.stop())
        self.assertEqual(client.stats()["lost_samples"], 0)

    def test_v9b_config_answered_with_enosys(self):
        self.board = Enosys38Board()
        args = board_args(self.board.port)
        client = self.start(args)
        self.assertTrue(wait_until(lambda: self.state() == icd.REJECTED))
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        for part in ("설정을 거부함", "ENOSYS", "-38"):
            self.assertIn(part, stats["detail"])
        self.assertIn("거부된 설정", view.state_text(stats))
        time.sleep(0.4)
        self.assertEqual(self.board.sessions, 1)
        self.assertEqual([item[0] for item in self.board.received], [sdrp.T_CONFIG])      # START를 보내지 않았다
        self.assertEqual(self.board.failures, [])

    def test_v10_board_ends_with_fault(self):
        # viewer-fault F1(FR-13 (1)). 보드가 수신 장애로 ACK(STOP, −5)를 보내 전송을 끝내면 표시기는 멈추고
        # 이유를 보인다. 형식 오류로 세지 않고 다시 접속하지 않는다. (viewer-preset 때는 형식 오류로 세고
        # 다시 접속하는 동작을 적어 둔 시험이었다.)
        self.board = BoardThread(fault_after=5)
        client = self.start(board_args(self.board.port))
        self.assertTrue(wait_until(lambda: not client.running()))
        time.sleep(1.0)                          # 다시 접속했다면 이 사이에 접속이 는다(RECONNECT_S 0.1)
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["detail"], "보드가 장애로 전송을 끝냄: EIO (-5)")
        self.assertEqual(view.state_text(stats), "정지 | 보드가 장애로 전송을 끝냄: EIO (-5)")
        self.assertEqual((stats["format_errors"], stats["link_errors"], stats["unverified_gaps"], stats["connects"]),
                         (0, 0, 0, 1))
        self.assertEqual((stats["data_msgs"], stats["samples"], stats["lost_samples"]), (5, 5 * 4096, 0))
        self.assertEqual(stats["board_fault_status"], sdrp.ST_EIO)
        self.assertEqual(len(self.board.lines("ICD_CONNECT ")), 1)
        self.assertEqual(len(self.board.lines("ICD_START ")), 1)
        self.assertEqual(len(self.board.lines("ICD_FAULT ")), 1)

    def test_f6_exit_code_and_summary_on_fault(self):
        self.board = BoardThread(fault_after=5)
        code, summary, text = run_main(["--preset", "board", "--host", "127.0.0.1", "--port", str(self.board.port),
                                        "--no-gui", "--duration", "10"])   # 끝나지 않으면 10초에 멈춘다(그때는 4가 아니다)
        self.assertEqual(code, 4, text)
        self.assertEqual((summary["state"], summary["board_fault_status"]), (icd.STOPPED, sdrp.ST_EIO))
        self.assertEqual(summary["detail"], "보드가 장애로 전송을 끝냄: EIO (-5)")
        self.assertEqual((summary["samples_per_ch"], summary["format_errors"], summary["connects"]), (5 * 4096, 0, 1))

    def test_f6_exit_codes(self):
        # 차례는 2(설정 거부), 4(보드가 장애로 끝냄), 3(샘플을 하나도 받지 못함), 0. 샘플을 받기 전에 장애로
        # 끝나도 4다.
        base = dict(state=icd.STOPPED, samples_per_ch=100, board_fault_status=0)
        self.assertEqual(cli.exit_code(base), 0)
        self.assertEqual(cli.exit_code(dict(base, samples_per_ch=0)), 3)
        self.assertEqual(cli.exit_code(dict(base, board_fault_status=-5)), 4)
        self.assertEqual(cli.exit_code(dict(base, board_fault_status=-5, samples_per_ch=0)), 4)
        self.assertEqual(cli.exit_code(dict(base, state=icd.REJECTED, samples_per_ch=0)), 2)
        self.assertEqual(cli.exit_code(dict(state=icd.STOPPED, samples_per_ch=0)), 3)    # 창에서 시작하지 않고 닫음

    def test_f6_normal_run_has_zero_fault_status(self):
        self.board = BoardThread()
        code, summary, text = run_main(["--preset", "board", "--host", "127.0.0.1", "--port", str(self.board.port),
                                        "--no-gui", "--duration", "2"])
        self.assertEqual(code, 0, text)
        self.assertEqual(summary["board_fault_status"], 0)


@unittest.skipUnless(HAVE_QT, "PyQt5 또는 pyqtgraph가 없음(젯슨에서 돈다)")
class PresetWindowTest(unittest.TestCase):
    """V11: 창의 수신 설정 칸이 프리셋의 값으로 시작한다."""

    @classmethod
    def setUpClass(cls):
        from iqviewer import window
        cls.window = window
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])

    def make(self, argv):
        made = []

        def factory(host, port, config, on_state=None, **_kwargs):
            made.append((host, port, dict(config)))
            raise RuntimeError("이 시험은 접속하지 않는다")

        win = self.window.MainWindow(cli.parse_args(argv + ["--quiet"]), factory)
        self.addCleanup(win.close)
        return win

    def fields(self, win):
        return (win.f_host.text(), win.f_fs.currentText(), win.f_bw.text(), win.f_full.value(),
                win.f_ch.currentIndex() + 1, win.f_pkt.value())

    def test_v11_board_fields(self):
        win = self.make(["--preset", "board"])
        self.assertEqual(self.fields(win), (BOARD_HOST, "2.56 MS/s", "2000000", 2048.0, 1, 4096))
        host, port, config, full_scale = win.read_fields()
        self.assertEqual((host, port, full_scale), (BOARD_HOST, 5000, 2048.0))
        self.assertEqual((config["fs_hz"], config["bw_hz"], config["ch_mask"]), (BOARD_FS, BOARD_BW, 1))
        self.assertEqual((win.settings.fs_hz, win.settings.full_scale), (BOARD_FS, 2048.0))

    def test_v11_sg_fields_unchanged(self):
        win = self.make([])
        self.assertEqual(self.fields(win), ("192.168.55.100", "1 MS/s", "1000000", 32767.0, 1, 4096))


if __name__ == "__main__":
    unittest.main()
