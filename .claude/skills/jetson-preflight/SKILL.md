---
name: jetson-preflight
description: 젯슨 연결, 시스템 버전, 시각, 메모리, 필요한 Python 패키지를 확인합니다. 젯슨에서 무언가를 실행하거나 측정하기 전, 또는 "젯슨 보이나", "젯슨 상태 확인" 같은 요청에 사용합니다.
---

# 젯슨 사전 확인

젯슨에서 코드를 실행하거나 측정하기 전에 한 번 수행합니다. 읽기만 하고 아무것도 바꾸지 않습니다.

## 준비

- 접속 대상은 사용자의 SSH 설정에 있는 젯슨입니다. 기본값은 USB 네트워크의 `192.168.55.1`이고, 계정 이름은 사용자에게 확인하거나 `~/.ssh/config`의 별칭을 씁니다. 계정 이름과 주소를 저장소 파일에 적지 않습니다.
- 명령은 Bash 도구에서 실행합니다. PowerShell은 여러 줄 명령의 따옴표를 깨뜨립니다.

## 절차

1. 접속 확인. 5초 안에 답이 없으면 멈추고 아래 "접속이 안 될 때"를 안내합니다.

   ```bash
   ssh -o BatchMode=yes -o ConnectTimeout=5 <대상> true && echo 접속됨
   ```

2. 한 번의 접속으로 정보를 모읍니다.

   ```bash
   ssh -o BatchMode=yes <대상> 'bash -s' <<'EOF'
   echo "model: $(tr -d '\0' < /proc/device-tree/model)"
   echo "l4t: $(head -n1 /etc/nv_tegra_release)"
   echo "arch: $(uname -m)  kernel: $(uname -r)"
   echo "python: $(python3 --version 2>&1)"
   python3 - <<'PY'
   import importlib
   for name in ("numpy", "scipy", "PyQt5.QtCore", "pyqtgraph"):
       try:
           mod = importlib.import_module(name)
           print("  %s %s" % (name, getattr(mod, "__version__", getattr(mod, "PYQT_VERSION_STR", "?"))))
       except Exception as e:
           print("  %s 없음 (%s)" % (name, e.__class__.__name__))
   PY
   echo "time: $(date -Is)  ntp: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || timedatectl | grep -i synchronized)"
   free -m | sed -n '1,3p'
   swapon --show 2>/dev/null | sed -n '1,5p'
   df -h / | tail -n1
   echo "power mode: $(nvpmodel -q 2>/dev/null | head -n1 || echo 확인 못 함)"
   echo "temp: $(cat /sys/devices/virtual/thermal/thermal_zone*/temp 2>/dev/null | tr '\n' ' ')"
   echo "listening: $(ss -ltn 2>/dev/null | awk 'NR>1{print $4}' | tr '\n' ' ')"
   echo "display: $(who | tr '\n' ';')"
   EOF
   ```

3. PC 시각과 비교합니다. `date -Is`를 PC에서도 실행해 차이가 2초를 넘으면 경고합니다. 시각이 틀리면 기록의 시각과 NFR의 반응 시간 측정을 믿을 수 없습니다.

## 판정

| 항목 | 통과 기준 | 통과하지 못하면 |
| --- | --- | --- |
| 모델 | 쓰려는 장비의 이름이 들어 있음: "Jetson Nano 2GB" 또는 "Jetson Orin Nano"(Orin Nano Super) | 다른 장비에 접속한 것. 멈추고 사용자에게 알림 |
| 시스템 | `aarch64`. Nano 2GB는 L4T R32, Orin Nano Super는 L4T R36 | [`docs/environment.md`](../../../docs/environment.md)와 다르면 문서를 고칠지 물음 |
| 시각 | PC와 2초 이내, NTP 동기 | 사용자에게 PC의 시간 서버와 USB 연결을 확인하게 안내 |
| 메모리 | available이 계획한 사용량의 2배 이상 | 젯슨의 브라우저나 다른 프로그램을 닫게 안내 |
| 패키지 | 실행할 프로그램이 쓰는 패키지가 있음 | `/jetson-offline-install` 안내 |
| 포트 | 쓰려는 포트가 비어 있음 | 어떤 프로그램이 쓰는지 `ss -ltnp`로 확인 |

장비가 둘입니다(Jetson Nano 2GB, Jetson Orin Nano Super). 결과에는 어느 장비에서 확인했는지 적고, 한 장비의 수치를 다른 장비의 결과로 쓰지 않습니다. Orin Nano Super의 화면은 VNC(`DISPLAY=:1`)이고, 시험 때의 값은 [`docs/environment.md`](../../../docs/environment.md)의 "Jetson Orin Nano Super" 절과 비교합니다. Orin 줄은 2026-12-30에 더했고 Nano 2GB에서 이 절차를 다시 돌려 본 것은 아닙니다.

결과는 표로 요약해 사용자에게 보여 줍니다. [`docs/environment.md`](../../../docs/environment.md)와 다른 값이 있으면 알려 주고, 사용자가 원하면 그 문서를 확인한 날짜와 함께 고칩니다.

## 접속이 안 될 때

- PC의 USB 네트워크 어댑터 주소가 `192.168.55.100/24`로 고정돼 있는지 확인합니다(`Get-NetIPAddress`). 젯슨이 주는 DHCP 주소는 15초마다 갱신돼 연결이 끊깁니다.
- 젯슨이 켜진 지 1분이 안 됐으면 기다립니다.
- 호스트 키가 바뀌었다는 경고가 나오면 멈추고 사용자에게 알립니다. 스스로 `known_hosts`를 고치지 않습니다.

## 하지 않는 것

- `sudo`가 필요한 확인(`tegrastats`의 일부 값, `nvpmodel -m` 변경, `jetson_clocks`)은 하지 않습니다. 필요하면 사용자가 실행할 명령을 안내합니다.
