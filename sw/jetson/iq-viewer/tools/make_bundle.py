"""젯슨 IQ 표시기 묶음(tar.gz)을 만든다. PC에서 실행한다.

    python sw/jetson/iq-viewer/tools/make_bundle.py [--deb <pyqtgraph .deb>] [--out <폴더>]

만든 묶음을 젯슨의 아무 폴더에 풀면 `./iq-viewer <주소>`로 실행된다(인터넷, sudo, pip 없이).
묶음에는 표시기(iqviewer/), 통신 형식 모듈(sdrp/), pyqtgraph 0.10.0(vendor/)이 들어간다.

pyqtgraph는 Ubuntu 18.04의 패키지 파일 python3-pyqtgraph_0.10.0-1_all.deb에서 꺼낸다(고치지 않음).
  출처: http://ports.ubuntu.com/ubuntu-ports/pool/universe/p/python-pyqtgraph/python3-pyqtgraph_0.10.0-1_all.deb
  버전: 0.10.0-1,  SHA-256: 아래 PYQTGRAPH_DEB_SHA256
  라이선스: MIT (pyqtgraph/util/colorama는 BSD-3-clause). 패키지의 copyright 파일을 묶음의 LICENSES/에 그대로 넣는다.
이 파일은 저장소에 없다(커밋하지 않음). 기본 위치는 저장소 최상위의 vendor/ 폴더다.

표준 라이브러리만 쓰고 Python 3.6에서도 동작한다(시험을 젯슨에서도 돌린다).
"""
import argparse
import gzip
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import time

PYQTGRAPH_DEB_NAME = "python3-pyqtgraph_0.10.0-1_all.deb"
PYQTGRAPH_DEB_SHA256 = "e1552298cc4a3b727c93ea8c30f37a043911e4ef94655cd606be9d57c4498626"
PYQTGRAPH_DEB_URL = ("http://ports.ubuntu.com/ubuntu-ports/pool/universe/p/python-pyqtgraph/"
                     + PYQTGRAPH_DEB_NAME)
PYQTGRAPH_VERSION = "0.10.0"

# .deb 안의 위치
DEB_PACKAGE_DIR = "usr/lib/python3/dist-packages/pyqtgraph/"
DEB_COPYRIGHT = "usr/share/doc/python3-pyqtgraph/copyright"

# 저장소 안의 위치(저장소 최상위 기준)
VIEWER_DIR = "sw/jetson/iq-viewer"
SOURCE_DIRS = (VIEWER_DIR + "/iqviewer", VIEWER_DIR + "/bundle")
SDRP_FILES = ("sw/shared/sdrp/sdrp.py", "sw/shared/sdrp/sdrp_udp.py")
TOOL_FILE = VIEWER_DIR + "/tools/make_bundle.py"
# 묶음의 맨 위에 그대로 놓는 파일(bundle/ 폴더의 것). 실행 권한을 주는 것은 EXECUTABLES.
BUNDLE_FILES = ("iq-viewer", "run_iqviewer.py", "add-desktop-icon.sh", "README.md")
EXECUTABLES = ("iq-viewer", "add-desktop-icon.sh")


class BundleError(Exception):
    """묶음을 만들 수 없는 이유. 글자를 그대로 사용자에게 보인다."""


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def repo_root():
    """이 파일의 위치에서 저장소 최상위를 찾는다."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", "..", ".."))


# ---------------------------------------------------------------- .deb 읽기

def _ar_members(data):
    """ar 묶음(.deb)의 {이름: 내용}."""
    if data[:8] != b"!<arch>\n":
        raise BundleError(".deb 파일이 아닙니다(ar 머리말이 없음)")
    members = {}
    pos = 8
    while pos + 60 <= len(data):
        header = data[pos:pos + 60]
        if header[58:60] != b"`\n":
            raise BundleError(".deb 파일이 깨졌습니다(ar 항목 머리말)")
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58].decode("ascii").strip())
        pos += 60
        members[name] = data[pos:pos + size]
        pos += size + (size & 1)
    return members


def read_deb(deb_path, expected_sha256=PYQTGRAPH_DEB_SHA256):
    """.deb에서 pyqtgraph 파일과 copyright 파일을 읽는다. → ({상대경로: 내용}, copyright 내용)

    풀기 전에 파일의 SHA-256이 expected_sha256과 같은지 확인한다.
    """
    if not os.path.isfile(deb_path):
        raise BundleError("pyqtgraph 패키지 파일이 없습니다: {}\n  {} 를 받아 --deb로 위치를 주세요(README의 "
                          "\"pyqtgraph 준비\")".format(deb_path, PYQTGRAPH_DEB_NAME))
    with open(deb_path, "rb") as handle:
        data = handle.read()
    actual = sha256_hex(data)
    if actual != expected_sha256:
        raise BundleError("pyqtgraph 패키지 파일의 SHA-256이 다릅니다.\n  기대: {}\n  실제: {}\n"
                          "  승인된 파일이 아니므로 묶음을 만들지 않습니다".format(expected_sha256, actual))
    members = _ar_members(data)
    names = [name for name in members if name.startswith("data.tar")]
    if len(names) != 1:
        raise BundleError(".deb에 data.tar가 없습니다")
    try:
        archive = tarfile.open(fileobj=io.BytesIO(members[names[0]]), mode="r:*")
    except tarfile.TarError as exc:
        raise BundleError(".deb의 {}를 읽지 못했습니다: {}".format(names[0], exc))
    files = {}
    copyright_text = None
    with archive:
        for member in archive.getmembers():
            name = member.name
            while name.startswith("./"):
                name = name[2:]
            if not member.isfile():
                continue
            if name == DEB_COPYRIGHT:
                copyright_text = archive.extractfile(member).read()
            elif name.startswith(DEB_PACKAGE_DIR):
                rel = name[len(DEB_PACKAGE_DIR):]
                if not rel or ".." in rel.split("/") or rel.startswith("/"):
                    raise BundleError(".deb에 이상한 경로가 있습니다: {}".format(member.name))
                files[rel] = archive.extractfile(member).read()
    if "__init__.py" not in files:
        raise BundleError(".deb에 pyqtgraph/__init__.py가 없습니다")
    if copyright_text is None:
        raise BundleError(".deb에 copyright 파일이 없습니다")
    return files, copyright_text


# ---------------------------------------------------------------- 저장소 읽기

def source_info(repo):
    """git에서 커밋, 커밋 시각, 묶음에 들어가는 파일의 커밋하지 않은 변경을 읽는다.

    → dict(commit, commit_full, commit_time, dirty_files). git을 쓸 수 없으면 BundleError.
    """
    def git(*args):
        try:
            out = subprocess.check_output(("git", "-C", repo) + args, stderr=subprocess.STDOUT)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise BundleError("git에서 커밋을 읽지 못했습니다({}). 저장소 안에서 실행하세요".format(exc))
        return out.decode("utf-8", "replace")

    full = git("rev-parse", "HEAD").strip()
    commit_time = int(git("log", "-1", "--format=%ct").strip())
    paths = list(SOURCE_DIRS) + list(SDRP_FILES) + [TOOL_FILE]
    status = git("-c", "core.quotepath=off", "status", "--porcelain", "--untracked-files=all", "--", *paths)
    dirty = []
    for line in status.splitlines():
        name = line[3:].strip().strip('"')
        if "__pycache__/" in name or name.endswith(".pyc"):
            continue
        dirty.append("{} {}".format(line[:2].strip() or "?", name))
    return dict(commit=full[:7], commit_full=full, commit_time=commit_time, dirty_files=dirty)


def _read_text(path):
    """저장소의 텍스트 파일을 읽어 줄바꿈을 LF로 맞춘다(Windows 작업 폴더에는 CRLF인 파일이 있다)."""
    with open(path, "rb") as handle:
        return handle.read().replace(b"\r\n", b"\n")


def collect_sources(repo):
    """저장소에서 묶음에 넣을 파일을 읽는다. → {묶음 안 상대경로: 내용}"""
    files = {}
    viewer = os.path.join(repo, *VIEWER_DIR.split("/"))
    package = os.path.join(viewer, "iqviewer")
    for name in sorted(os.listdir(package)):
        if name.endswith(".py"):
            files["iqviewer/" + name] = _read_text(os.path.join(package, name))
    if "iqviewer/__main__.py" not in files:
        raise BundleError("표시기 소스가 없습니다: {}".format(package))
    for rel in SDRP_FILES:
        files["sdrp/" + rel.rsplit("/", 1)[1]] = _read_text(os.path.join(repo, *rel.split("/")))
    for name in BUNDLE_FILES:
        files[name] = _read_text(os.path.join(viewer, "bundle", name))
    return files


# ---------------------------------------------------------------- 묶음 쓰기

def _iso(epoch):
    """UTC 시각 글자(만든 장비의 시간대에 따라 묶음이 달라지지 않게 UTC로 적는다)."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _version_text(info, top, file_count, deb_sha256):
    lines = ["name: {}".format(top),
             "commit: {}".format(info["commit_full"]),
             "commit_time: {}".format(_iso(info["commit_time"])),
             "dirty: {}".format("yes" if info["dirty_files"] else "no")]
    for item in info["dirty_files"]:
        lines.append("dirty_file: {}".format(item))
    lines += ["files: {}".format(file_count),
              "pyqtgraph: {} ({}, SHA-256 {})".format(PYQTGRAPH_VERSION, PYQTGRAPH_DEB_NAME, deb_sha256),
              "built_with: {}".format(TOOL_FILE),
              "source: 저장소 jetson-study의 {}/iqviewer, sw/shared/sdrp".format(VIEWER_DIR)]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _licenses_readme(deb_sha256):
    text = """# 다른 사람이 만든 코드

| 이름 | 버전 | 어디에 | 라이선스 | 출처 |
| --- | --- | --- | --- | --- |
| pyqtgraph | {version} | `vendor/pyqtgraph/` | MIT (`util/colorama`는 BSD-3-clause) | Ubuntu 18.04 패키지 `{name}` |

- 내려받은 주소: {url}
- 패키지 파일의 SHA-256: `{sha}`
- 패키지 파일의 `usr/lib/python3/dist-packages/pyqtgraph/`를 고치지 않고 그대로 넣었습니다.
- 저작권과 라이선스 전문: [`pyqtgraph-copyright.txt`](pyqtgraph-copyright.txt) (패키지의 `{copyright}` 파일 그대로)
""".format(version=PYQTGRAPH_VERSION, name=PYQTGRAPH_DEB_NAME, url=PYQTGRAPH_DEB_URL, sha=deb_sha256,
           copyright=DEB_COPYRIGHT)
    return text.encode("utf-8")


def _write_tar(path, top, files, mtime):
    """files({상대경로: 내용})를 tar.gz로 쓴다. 이름순, 소유자 0, 같은 입력이면 같은 바이트."""
    folders = set()
    for rel in files:
        parts = rel.split("/")[:-1]
        for depth in range(1, len(parts) + 1):
            folders.add("/".join(parts[:depth]))
    entries = [(top, None)] + [(top + "/" + rel, None) for rel in folders]
    entries += [(top + "/" + rel, data) for rel, data in files.items()]
    entries.sort(key=lambda item: item[0])
    with open(path, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as archive:
                for name, data in entries:
                    info = tarfile.TarInfo(name)
                    info.mtime = mtime
                    info.uid = info.gid = 0
                    info.uname = info.gname = "root"
                    if data is None:
                        info.type = tarfile.DIRTYPE
                        info.mode = 0o755
                        archive.addfile(info)
                    else:
                        info.size = len(data)
                        info.mode = 0o755 if name[len(top) + 1:] in EXECUTABLES else 0o644
                        archive.addfile(info, io.BytesIO(data))


def build(repo, deb, out, deb_sha256=PYQTGRAPH_DEB_SHA256, info=None):
    """묶음을 만든다. → dict(path, name, top, size, sha256, files)

    repo: 저장소 최상위, deb: pyqtgraph .deb, out: 묶음을 둘 폴더.
    deb_sha256: .deb가 가져야 하는 해시(시험에서 가짜 .deb를 쓸 때만 바꾼다).
    info: source_info()의 결과. 주지 않으면 git에서 읽는다(시험과 git이 없는 곳에서는 직접 준다).
    """
    # 패키지 파일을 먼저 확인한다(승인된 파일이 아니면 다른 것을 읽기 전에 그만둔다).
    vendor, copyright_text = read_deb(deb, deb_sha256)
    if info is None:
        info = source_info(repo)
    files = collect_sources(repo)
    for rel, data in vendor.items():
        files["vendor/pyqtgraph/" + rel] = data
    files["LICENSES/pyqtgraph-copyright.txt"] = copyright_text
    files["LICENSES/README.md"] = _licenses_readme(deb_sha256)
    for name in EXECUTABLES:
        if b"\r" in files[name]:
            raise BundleError("실행 스크립트 {}에 CR이 있습니다".format(name))
    top = "iq-viewer-{}{}".format(info["commit"], "-dirty" if info["dirty_files"] else "")
    # VERSION과 MANIFEST.sha256까지 센 파일 수
    files["VERSION"] = _version_text(info, top, len(files) + 2, deb_sha256)
    manifest = "".join("{}  {}\n".format(sha256_hex(files[rel]), rel) for rel in sorted(files))
    files["MANIFEST.sha256"] = manifest.encode("utf-8")
    if not os.path.isdir(out):
        os.makedirs(out)
    path = os.path.join(out, top + ".tar.gz")
    _write_tar(path, top, files, info["commit_time"])
    with open(path, "rb") as handle:
        data = handle.read()
    return dict(path=path, name=os.path.basename(path), top=top, size=len(data), sha256=sha256_hex(data),
                files=len(files), dirty_files=list(info["dirty_files"]))


def main(argv=None, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    root = repo_root()
    parser = argparse.ArgumentParser(description="젯슨 IQ 표시기 묶음(tar.gz)을 만든다")
    parser.add_argument("--deb", default=os.path.join(root, "vendor", PYQTGRAPH_DEB_NAME),
                        help="pyqtgraph 패키지 파일. 기본: 저장소 최상위의 vendor/" + PYQTGRAPH_DEB_NAME)
    parser.add_argument("--out", default=os.path.join(root, "build"), help="묶음을 둘 폴더. 기본: 저장소 최상위의 build/")
    args = parser.parse_args(argv)
    try:
        result = build(root, args.deb, args.out)
    except BundleError as exc:
        err.write("묶음을 만들지 못했습니다: {}\n".format(exc))
        return 1
    out.write("묶음: {}\n".format(os.path.relpath(result["path"])))
    out.write("크기: {:,} 바이트, 파일 {}개\n".format(result["size"], result["files"]))
    out.write("SHA-256: {}\n".format(result["sha256"]))
    if result["dirty_files"]:
        out.write("주의: 커밋하지 않은 변경이 들어 있습니다(이름에 -dirty):\n")
        for item in result["dirty_files"]:
            out.write("  {}\n".format(item))
    out.write("젯슨에서: tar xzf {} && cd {} && ./iq-viewer <주소>\n".format(result["name"], result["top"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
