"""표시기 묶음(tools/make_bundle.py, bundle/) 시험 B1–B8. 작업 261205-board-rx viewer-bundle.

B1–B7은 시험이 만든 작은 가짜 .deb로 돈다. B8은 실제 pyqtgraph .deb가 저장소 최상위의 vendor/에 있을 때만 돈다.
실행 스크립트 시험(B7)은 sh와 sha256sum이 있을 때만 돈다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
"""
import gzip
import hashlib
import io
import lzma
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import make_bundle  # noqa: E402

REPO = make_bundle.repo_root()
REAL_DEB = os.path.join(REPO, "vendor", make_bundle.PYQTGRAPH_DEB_NAME)
SH = shutil.which("sh")
SHA256SUM = shutil.which("sha256sum")
INFO = dict(commit="abc1234", commit_full="abc1234" + "0" * 33, commit_time=1700000000, dirty_files=[])

FAKE_COPYRIGHT = b"Files: *\nLicense: MIT\n"
FAKE_PACKAGE = {
    "__init__.py": b"__version__ = '0.10.0'\n",
    "graphicsItems/__init__.py": b"",
    "graphicsItems/PlotItem.py": b"# plot\r\n",      # 다른 사람의 코드는 바이트를 그대로 둔다
    "examples/hello.py": b"print('hi')\n",
}


def _ar(members):
    out = [b"!<arch>\n"]
    for name, data in members:
        header = "{:<16}{:<12}{:<6}{:<6}{:<8}{:<10}`\n".format(name, 0, 0, 0, "100644", len(data))
        out.append(header.encode("ascii"))
        out.append(data)
        if len(data) & 1:
            out.append(b"\n")
    return b"".join(out)


def make_fake_deb(path, package=None, with_copyright=True):
    """ar 안에 debian-binary, control.tar.gz, data.tar.xz가 든 작은 .deb를 만든다. → SHA-256"""
    package = FAKE_PACKAGE if package is None else package
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w", format=tarfile.GNU_FORMAT) as archive:
        entries = [("./" + make_bundle.DEB_PACKAGE_DIR + rel, body) for rel, body in sorted(package.items())]
        entries.append(("./usr/lib/python3/dist-packages/pyqtgraph-0.10.0.egg-info", b"Name: pyqtgraph\n"))
        if with_copyright:
            entries.append(("./" + make_bundle.DEB_COPYRIGHT, FAKE_COPYRIGHT))
        folder = tarfile.TarInfo("./usr")
        folder.type = tarfile.DIRTYPE
        archive.addfile(folder)
        for name, body in entries:
            info = tarfile.TarInfo(name)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
    control = io.BytesIO()
    with gzip.GzipFile(fileobj=control, mode="wb", mtime=0) as zipped:
        zipped.write(b"")
    blob = _ar([("debian-binary", b"2.0\n"), ("control.tar.gz", control.getvalue()),
                ("data.tar.xz", lzma.compress(data.getvalue()))])
    with open(path, "wb") as handle:
        handle.write(blob)
    return hashlib.sha256(blob).hexdigest()


def tar_members(path):
    """→ ({이름: TarInfo}, {이름: 내용})"""
    infos, bodies = {}, {}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive.getmembers():
            infos[member.name] = member
            if member.isfile():
                bodies[member.name] = archive.extractfile(member).read()
    return infos, bodies


def extract(path, target):
    """묶음을 target에 푼다(젯슨의 tar xzf를 대신함. 파일 권한을 tar에 적힌 대로 준다)."""
    infos, bodies = tar_members(path)
    for name, info in infos.items():
        place = os.path.join(target, *name.split("/"))
        if info.isdir():
            if not os.path.isdir(place):
                os.makedirs(place)
            continue
        if not os.path.isdir(os.path.dirname(place)):
            os.makedirs(os.path.dirname(place))
        with open(place, "wb") as handle:
            handle.write(bodies[name])
        os.chmod(place, info.mode)


class BundleCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="iqbundle-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.deb = os.path.join(self.tmp, "fake.deb")
        self.deb_sha = make_fake_deb(self.deb)

    def build(self, out="out", info=None, **kwargs):
        kwargs.setdefault("deb_sha256", self.deb_sha)
        return make_bundle.build(REPO, kwargs.pop("deb", self.deb), os.path.join(self.tmp, out),
                                 info=dict(INFO) if info is None else info, **kwargs)


class BundleContentTest(BundleCase):
    def test_b1_files(self):
        """B1: 설계의 파일이 모두 있고 시험, __pycache__, 모의 보드는 없다."""
        result = self.build()
        self.assertEqual(result["top"], "iq-viewer-abc1234")
        self.assertEqual(result["name"], "iq-viewer-abc1234.tar.gz")
        infos, bodies = tar_members(result["path"])
        top = result["top"] + "/"
        names = set(name[len(top):] for name in bodies)
        for name in ("iq-viewer", "run_iqviewer.py", "add-desktop-icon.sh", "README.md", "VERSION",
                     "MANIFEST.sha256", "LICENSES/README.md", "LICENSES/pyqtgraph-copyright.txt",
                     "sdrp/sdrp.py", "sdrp/sdrp_udp.py", "vendor/pyqtgraph/__init__.py",
                     "vendor/pyqtgraph/graphicsItems/PlotItem.py", "vendor/pyqtgraph/examples/hello.py"):
            self.assertIn(name, names)
        package = os.path.join(REPO, "sw", "jetson", "iq-viewer", "iqviewer")
        sources = sorted(name for name in os.listdir(package) if name.endswith(".py"))
        self.assertIn("__main__.py", sources)
        self.assertEqual(sorted(name[len("iqviewer/"):] for name in names if name.startswith("iqviewer/")), sources)
        self.assertEqual(sorted(name for name in names if name.startswith("sdrp/")),
                         ["sdrp/sdrp.py", "sdrp/sdrp_udp.py"])
        for name in names:
            self.assertNotIn("__pycache__", name)
            self.assertNotIn("tests", name.split("/"))
            self.assertFalse(name.endswith(".pyc"), name)
            self.assertNotIn(name.rsplit("/", 1)[-1], ("fw_board.py", "board_sim.py", "test_bundle.py",
                                                      "make_bundle.py", "pyqtgraph-0.10.0.egg-info"))
        # 모든 항목이 맨 위 폴더 하나 아래에 있다
        for name in infos:
            self.assertTrue(name == result["top"] or name.startswith(top), name)
        self.assertEqual(result["files"], len(bodies))
        # 다른 사람의 코드와 저작권 파일은 바이트 그대로, 우리 파일은 LF
        self.assertEqual(bodies[top + "vendor/pyqtgraph/graphicsItems/PlotItem.py"], b"# plot\r\n")
        self.assertEqual(bodies[top + "LICENSES/pyqtgraph-copyright.txt"], FAKE_COPYRIGHT)
        for name, body in bodies.items():
            if not name.startswith(top + "vendor/"):
                self.assertNotIn(b"\r", body, name)
        licenses = bodies[top + "LICENSES/README.md"].decode("utf-8")
        for text in ("pyqtgraph", "0.10.0", "MIT", "BSD-3-clause", self.deb_sha, make_bundle.PYQTGRAPH_DEB_URL):
            self.assertIn(text, licenses)

    def test_b2_manifest(self):
        """B2: MANIFEST.sha256에 자기 자신을 뺀 모든 파일이 한 줄씩 있고 해시가 맞다."""
        result = self.build()
        _, bodies = tar_members(result["path"])
        top = result["top"] + "/"
        lines = bodies[top + "MANIFEST.sha256"].decode("utf-8").splitlines()
        listed = {}
        for line in lines:
            digest, name = line.split("  ", 1)
            self.assertNotIn(name, listed)
            listed[name] = digest
        expected = set(name[len(top):] for name in bodies) - {"MANIFEST.sha256"}
        self.assertEqual(set(listed), expected)
        for name, digest in listed.items():
            self.assertEqual(digest, hashlib.sha256(bodies[top + name]).hexdigest(), name)
        self.assertEqual([line.split("  ", 1)[1] for line in lines], sorted(listed))

    def test_b3_version_and_dirty(self):
        """B3: VERSION에 커밋, 변경 여부, 시각이 있다. 변경이 있으면 이름과 VERSION에 dirty."""
        result = self.build()
        _, bodies = tar_members(result["path"])
        version = bodies[result["top"] + "/VERSION"].decode("utf-8")
        self.assertIn("commit: " + INFO["commit_full"] + "\n", version)
        self.assertIn("commit_time: 2023-11-14T22:13:20Z\n", version)
        self.assertIn("dirty: no\n", version)
        self.assertIn("files: {}\n".format(result["files"]), version)
        self.assertIn("pyqtgraph: 0.10.0", version)
        self.assertIn(self.deb_sha, version)

        info = dict(INFO, dirty_files=["M sw/jetson/iq-viewer/iqviewer/view.py"])
        dirty = self.build(out="dirty", info=info)
        self.assertEqual(dirty["name"], "iq-viewer-abc1234-dirty.tar.gz")
        _, bodies = tar_members(dirty["path"])
        version = bodies["iq-viewer-abc1234-dirty/VERSION"].decode("utf-8")
        self.assertIn("dirty: yes\n", version)
        self.assertIn("dirty_file: M sw/jetson/iq-viewer/iqviewer/view.py\n", version)

    def test_b3_source_info_from_git(self):
        """B3: git이 있는 저장소에서는 커밋과 시각을 git에서 읽는다(젯슨의 사본처럼 git이 없으면 건너뜀)."""
        if not os.path.exists(os.path.join(REPO, ".git")) or not shutil.which("git"):
            self.skipTest("git 저장소가 아님")
        info = make_bundle.source_info(REPO)
        head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"]).decode().strip()
        self.assertEqual(info["commit_full"], head)
        self.assertEqual(info["commit"], head[:7])
        self.assertGreater(info["commit_time"], 1700000000)
        self.assertIsInstance(info["dirty_files"], list)

    def test_b3_no_git_is_an_error(self):
        """B3: git 저장소가 아닌 곳에서 커밋을 주지 않으면 만들지 않는다."""
        with self.assertRaises(make_bundle.BundleError):
            make_bundle.source_info(self.tmp)

    def test_b4_reproducible(self):
        """B4: 같은 입력으로 두 번 만들면 같은 파일이 나온다."""
        first = self.build(out="one")
        second = self.build(out="two")
        self.assertEqual(first["sha256"], second["sha256"])
        with open(first["path"], "rb") as handle:
            self.assertEqual(hashlib.sha256(handle.read()).hexdigest(), first["sha256"])
        self.assertEqual(os.path.getsize(first["path"]), first["size"])
        # gzip 머리말의 시각(4–7번째 바이트)과 파일 이름이 비어 있어야 만든 때에 따라 달라지지 않는다
        with open(first["path"], "rb") as handle:
            header = handle.read(10)
        self.assertEqual(header[:4], b"\x1f\x8b\x08\x00")
        self.assertEqual(header[4:8], b"\x00\x00\x00\x00")

    def test_b5_wrong_deb_hash(self):
        """B5: 해시가 다른 .deb로는 만들지 않는다."""
        with self.assertRaises(make_bundle.BundleError) as caught:
            self.build(deb_sha256=make_bundle.PYQTGRAPH_DEB_SHA256)
        self.assertIn("SHA-256이 다릅니다", str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "out")))

    def test_b5_cli_exit_code(self):
        """B5: 명령줄로 실행하면 이유를 출력하고 0이 아닌 값으로 끝난다."""
        out, err = io.StringIO(), io.StringIO()
        target = os.path.join(self.tmp, "cli")
        code = make_bundle.main(["--deb", self.deb, "--out", target], out=out, err=err)
        self.assertEqual(code, 1)
        self.assertIn("묶음을 만들지 못했습니다", err.getvalue())
        self.assertIn("SHA-256이 다릅니다", err.getvalue())
        self.assertEqual(out.getvalue(), "")
        self.assertFalse(os.path.exists(target))

    def test_b5_missing_or_broken_deb(self):
        """B5: .deb가 없거나, .deb가 아니거나, 안에 필요한 파일이 없으면 만들지 않는다."""
        with self.assertRaises(make_bundle.BundleError) as caught:
            self.build(deb=os.path.join(self.tmp, "none.deb"))
        self.assertIn("없습니다", str(caught.exception))
        junk = os.path.join(self.tmp, "junk.deb")
        with open(junk, "wb") as handle:
            handle.write(b"not a deb")
        with self.assertRaises(make_bundle.BundleError):
            self.build(deb=junk, deb_sha256=hashlib.sha256(b"not a deb").hexdigest())
        bare = os.path.join(self.tmp, "bare.deb")
        with self.assertRaises(make_bundle.BundleError) as caught:
            self.build(deb=bare, deb_sha256=make_fake_deb(bare, with_copyright=False))
        self.assertIn("copyright", str(caught.exception))
        empty = os.path.join(self.tmp, "empty.deb")
        with self.assertRaises(make_bundle.BundleError) as caught:
            self.build(deb=empty, deb_sha256=make_fake_deb(empty, package={"other.py": b""}))
        self.assertIn("__init__.py", str(caught.exception))

    def test_b6_modes_and_line_endings(self):
        """B6: 실행 스크립트 두 개만 0755, 나머지 파일 0644, 폴더 0755. 소유자 0. 스크립트에 CR 없음."""
        result = self.build()
        infos, bodies = tar_members(result["path"])
        top = result["top"] + "/"
        for name, info in infos.items():
            self.assertEqual((info.uid, info.gid), (0, 0), name)
            self.assertEqual(info.mtime, INFO["commit_time"], name)
            if info.isdir():
                self.assertEqual(info.mode, 0o755, name)
            elif name[len(top):] in ("iq-viewer", "add-desktop-icon.sh"):
                self.assertEqual(info.mode, 0o755, name)
            else:
                self.assertTrue(info.isfile(), name)
                self.assertEqual(info.mode, 0o644, name)
        self.assertEqual(sorted(infos), list(infos))
        for name in ("iq-viewer", "add-desktop-icon.sh"):
            self.assertTrue(bodies[top + name].startswith(b"#!/bin/sh\n"), name)
            self.assertNotIn(b"\r", bodies[top + name])
        folders = set(name for name, info in infos.items() if info.isdir())
        for name in bodies:
            self.assertIn(name.rsplit("/", 1)[0], folders, name)


class LineEndingTest(BundleCase):
    def test_b6_crlf_sources_become_lf(self):
        """B6: 작업 폴더의 파일이 CRLF여도(Windows) 묶음에는 LF로 들어간다. 저장소의 사본에 CRLF를 넣어 만든다."""
        repo = os.path.join(self.tmp, "repo")
        viewer = os.path.join(repo, "sw", "jetson", "iq-viewer")
        shutil.copytree(os.path.join(REPO, "sw", "jetson", "iq-viewer", "iqviewer"), os.path.join(viewer, "iqviewer"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(REPO, "sw", "jetson", "iq-viewer", "bundle"), os.path.join(viewer, "bundle"))
        os.makedirs(os.path.join(repo, "sw", "shared", "sdrp"))
        for name in ("sdrp.py", "sdrp_udp.py"):
            shutil.copy(os.path.join(REPO, "sw", "shared", "sdrp", name), os.path.join(repo, "sw", "shared", "sdrp"))
        expected = {}
        for folder, _, names in os.walk(repo):
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as handle:
                    unix = handle.read().replace(b"\r\n", b"\n")
                self.assertNotIn(b"\r", unix, path)
                with open(path, "wb") as handle:
                    handle.write(unix.replace(b"\n", b"\r\n"))
                expected[os.path.relpath(path, repo).replace(os.sep, "/")] = unix
        result = make_bundle.build(repo, self.deb, os.path.join(self.tmp, "out"), deb_sha256=self.deb_sha,
                                   info=dict(INFO))
        _, bodies = tar_members(result["path"])
        top = result["top"] + "/"
        checked = 0
        for rel, unix in expected.items():
            if rel.startswith("sw/shared/sdrp/"):
                name = "sdrp/" + rel.rsplit("/", 1)[1]
            else:
                name = rel[len("sw/jetson/iq-viewer/"):]
                if name.startswith("bundle/"):
                    name = name[len("bundle/"):]
            self.assertEqual(bodies[top + name], unix, name)
            checked += 1
        self.assertGreaterEqual(checked, 14)


FAKE_PYTHON = """#!/bin/sh
for arg in "$@"; do echo "ARG:$arg"; done
echo "PYTHONPATH:$PYTHONPATH"
echo "SDRP_PATH:$SDRP_PATH"
echo "PYTHONIOENCODING:$PYTHONIOENCODING"
echo "DISPLAY:$DISPLAY"
"""


@unittest.skipUnless(SH, "sh가 없어 실행 스크립트를 돌릴 수 없음")
class LauncherTest(BundleCase):
    """B7: 실행 스크립트의 인수 해석. python3 자리에 받은 인수와 환경을 적는 가짜를 둔다."""

    def setUp(self):
        super(LauncherTest, self).setUp()
        result = self.build()
        extract(result["path"], os.path.join(self.tmp, "x"))
        self.folder = os.path.join(self.tmp, "x", result["top"])
        self.fake = os.path.join(self.tmp, "fakepython")
        with io.open(self.fake, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(FAKE_PYTHON)
        os.chmod(self.fake, 0o755)
        self.cwd = os.path.join(self.tmp, "elsewhere")
        os.mkdir(self.cwd)

    def run_script(self, script, *args, **env_extra):
        env = dict(os.environ)
        for name in ("DISPLAY", "PYTHONPATH", "SDRP_PATH"):
            env.pop(name, None)
        env["IQVIEWER_PYTHON"] = self.fake.replace("\\", "/")
        env.update(env_extra)
        process = subprocess.Popen([SH, os.path.join(self.folder, script).replace("\\", "/")] + list(args),
                                   cwd=self.cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = process.communicate()
        return process.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")

    def launched(self, *args, **env_extra):
        code, out, err = self.run_script("iq-viewer", *args, **env_extra)
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        values = dict(line.split(":", 1) for line in lines if not line.startswith("ARG:"))
        return [line[4:] for line in lines if line.startswith("ARG:")], values

    def test_b7_host_only(self):
        """./iq-viewer <주소> → --preset board --host <주소> --start"""
        args, env = self.launched("192.0.2.7")
        self.assertTrue(args[0].replace("\\", "/").endswith(os.path.basename(self.folder) + "/run_iqviewer.py"))
        self.assertEqual(args[1:], ["--preset", "board", "--host", "192.0.2.7", "--start"])
        bundle = os.path.basename(self.folder)
        self.assertTrue(env["PYTHONPATH"].split(":")[0].endswith(bundle + "/vendor"), env["PYTHONPATH"])
        self.assertTrue(env["SDRP_PATH"].endswith(bundle + "/sdrp"), env["SDRP_PATH"])
        self.assertEqual(env["PYTHONIOENCODING"], "utf-8")
        self.assertEqual(env["DISPLAY"], ":0")

    def test_b7_host_with_options(self):
        """./iq-viewer <주소> <옵션…> → 옵션을 그대로 덧붙인다(빈칸이 든 값도)."""
        args, env = self.launched("192.0.2.7", "--port", "5001", "--screenshot", "a b.png", DISPLAY=":7")
        self.assertEqual(args[1:], ["--preset", "board", "--host", "192.0.2.7", "--start",
                                    "--port", "5001", "--screenshot", "a b.png"])
        self.assertEqual(env["DISPLAY"], ":7")

    def test_b7_keeps_inherited_pythonpath_behind(self):
        """PYTHONPATH가 이미 있으면 묶음의 vendor/를 앞에 두고 있던 값을 뒤에 남긴다."""
        _, env = self.launched("192.0.2.7", PYTHONPATH="/somewhere/else")
        parts = env["PYTHONPATH"].split(":")
        self.assertTrue(parts[0].endswith(os.path.basename(self.folder) + "/vendor"), env["PYTHONPATH"])
        self.assertTrue(env["PYTHONPATH"].endswith("/somewhere/else"), env["PYTHONPATH"])

    def test_b7_options_only(self):
        """./iq-viewer -<옵션>… → 프리셋을 정하지 않고 그대로 넘긴다."""
        args, _ = self.launched("--start", "--host", "192.0.2.9")
        self.assertEqual(args[1:], ["--start", "--host", "192.0.2.9"])
        args, _ = self.launched("--help")
        self.assertEqual(args[1:], ["--help"])

    def test_b7_no_arguments(self):
        """./iq-viewer (인수 없음) → 사용법을 출력하고 2로 끝난다. 표시기를 띄우지 않는다."""
        code, out, err = self.run_script("iq-viewer")
        self.assertEqual(code, 2)
        self.assertIn("사용법", err)
        self.assertNotIn("ARG:", out)

    def test_b7_version(self):
        """./iq-viewer --version → VERSION을 출력한다."""
        code, out, _ = self.run_script("iq-viewer", "--version")
        self.assertEqual(code, 0)
        self.assertIn("commit: " + INFO["commit_full"], out)
        self.assertNotIn("ARG:", out)

    @unittest.skipUnless(SHA256SUM, "sha256sum이 없음")
    def test_b7_verify(self):
        """./iq-viewer --verify → 파일이 맞으면 0, 하나라도 바뀌면 1."""
        code, out, err = self.run_script("iq-viewer", "--verify")
        self.assertEqual(code, 0, err)
        self.assertIn("모두 맞음", out)
        self.assertNotIn("ARG:", out)
        with open(os.path.join(self.folder, "iqviewer", "view.py"), "ab") as handle:
            handle.write(b"# changed\n")
        code, out, err = self.run_script("iq-viewer", "--verify")
        self.assertEqual(code, 1)
        self.assertIn("다릅니다", err)

    def test_b7_runs_the_bundled_viewer(self):
        """진짜 python으로 --help를 실행한다. 지금 폴더에 다른 iqviewer가 있어도 묶음의 것을 쓴다."""
        decoy = os.path.join(self.cwd, "iqviewer")
        os.mkdir(decoy)
        with open(os.path.join(decoy, "__init__.py"), "w") as handle:
            handle.write("raise RuntimeError('wrong iqviewer')\n")
        code, out, err = self.run_script("iq-viewer", "--help",
                                         IQVIEWER_PYTHON=sys.executable.replace("\\", "/"))
        self.assertEqual(code, 0, err)
        self.assertIn("--preset", out)
        self.assertNotIn("wrong iqviewer", err)

    def test_b7_desktop_icon(self):
        """add-desktop-icon.sh <주소> → 바탕화면 폴더에 iq-viewer.desktop 하나. Exec가 묶음을 가리킨다."""
        desktop = os.path.join(self.tmp, "Desktop")
        os.mkdir(desktop)
        code, out, err = self.run_script("add-desktop-icon.sh", "192.0.2.7", "--fc", "2400000000",
                                         IQVIEWER_DESKTOP_DIR=desktop.replace("\\", "/"))
        self.assertEqual(code, 0, err)
        self.assertEqual(os.listdir(desktop), ["iq-viewer.desktop"])
        with io.open(os.path.join(desktop, "iq-viewer.desktop"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertTrue(text.startswith("[Desktop Entry]\n"))
        self.assertIn("Type=Application\n", text)
        self.assertIn("Terminal=false\n", text)
        line = [item for item in text.splitlines() if item.startswith("Exec=")][0]
        self.assertTrue(line.endswith(os.path.basename(self.folder) + '/iq-viewer" 192.0.2.7 --fc 2400000000'), line)
        # 주소가 없거나 옵션으로 시작하면 만들지 않는다
        os.remove(os.path.join(desktop, "iq-viewer.desktop"))
        for args in ((), ("--fc",)):
            code, _, err = self.run_script("add-desktop-icon.sh", *args, IQVIEWER_DESKTOP_DIR=desktop.replace("\\", "/"))
            self.assertEqual(code, 2)
            self.assertIn("사용법", err)
        self.assertEqual(os.listdir(desktop), [])


@unittest.skipUnless(os.path.isfile(REAL_DEB), "실제 pyqtgraph .deb가 vendor/에 없음")
class RealDebTest(unittest.TestCase):
    def test_b8_real_deb(self):
        """B8: 실제 .deb로 만든다. pyqtgraph 0.10.0의 파일과 저작권 파일이 들어간다."""
        tmp = tempfile.mkdtemp(prefix="iqbundle-")
        self.addCleanup(shutil.rmtree, tmp, True)
        result = make_bundle.build(REPO, REAL_DEB, tmp, info=dict(INFO))
        again = make_bundle.build(REPO, REAL_DEB, os.path.join(tmp, "again"), info=dict(INFO))
        self.assertEqual(result["sha256"], again["sha256"])
        _, bodies = tar_members(result["path"])
        top = result["top"] + "/"
        vendor = [name for name in bodies if name.startswith(top + "vendor/pyqtgraph/")]
        self.assertEqual(len(vendor), 324)
        self.assertIn(b"__version__ = '0.10.0'", bodies[top + "vendor/pyqtgraph/__init__.py"])
        copyright_text = bodies[top + "LICENSES/pyqtgraph-copyright.txt"].decode("utf-8")
        self.assertIn("License: MIT", copyright_text)
        self.assertIn("BSD-3-clause", copyright_text)
        self.assertIn(make_bundle.PYQTGRAPH_DEB_SHA256, bodies[top + "LICENSES/README.md"].decode("utf-8"))
        self.assertIn(make_bundle.PYQTGRAPH_DEB_SHA256, bodies[top + "VERSION"].decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
