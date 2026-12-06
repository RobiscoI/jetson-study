### 목적

팀 ICD(v1.0, PR #6의 v1.1)는 명령과 DATA를 모두 TCP로 보냅니다. 스펙트럼 표시나 신호 검출처럼 늦은 샘플보다 최신 샘플이 중요한 용도를 위해, **DATA만 UDP로도 받을 수 있게** 하는 하위 호환 확장을 제안합니다. 판 번호는 v1.1 다음 판 후보입니다.

- 명령(CONFIG, START, STOP, ACK)은 지금처럼 TCP로 보냅니다. 새 명령 TRANSPORT(0x13, Payload 8바이트)로 PC가 DATA 경로(TCP 또는 UDP)와 받을 UDP 포트를 알립니다.
- DATA 형식, 헤더 `version`(1), 포트 5000, TCP 모드의 동작은 그대로입니다. UDP로 보내는 DATA의 `seq`는 따로 셉니다(START마다 0부터).
- ICD는 모르는 명령을 받은 보드의 처리를 정하지 않았지만(Issue #5의 2), 팀의 두 보드 서버(`sdr_server.c`, `icd_server.c`)는 ACK(−38)로 답합니다(코드 읽기, 실행 안 함). 그래서 PC는 −38을 받으면 TCP로 계속하면 됩니다.
- 얻는 것: 보드가 TCP ACK를 기다리지 않습니다(데이터그램 송신이 끝나면 링 블록을 다시 씀). 보드가 건너뛴 샘플은 수집 중단 대신 `first_sample`의 빈 구간으로 드러납니다(초안 13절 8을 건너뛰기로 정할 때). TCP의 ring full이 UDP로 풀린다고 확인한 것은 아닙니다.
- 대가: 손실이 생길 수 있습니다. 데이터그램마다 수신 처리가 듭니다(25.6 MS/s 1채널이면 초당 약 7만 1천 개). GbE 전송 한계는 늘지 않습니다(계산). UDP 전송 중에 PC가 소리 없이 사라지면 보드가 알아챌 방법(keepalive 등)이 새로 필요합니다.

초안 전문은 첫 댓글에 붙입니다. 이 Issue에서 정하고 싶은 것은 초안 13절 "팀에 확인할 것"입니다. ICD가 정하지 않은 동작은 Issue #5에서 정하고, 이 제안은 그 답에 맞춥니다.

### 완료 조건

- 초안 13절의 항목마다 팀 결정을 이 Issue에 기록
- 채택하면 v1.1 다음 판 ICD에 반영하고 보드·PC 구현 작업을 따로 등록. 채택하지 않으면 이유를 기록하고 닫음

### 영역

PS 펌웨어 (sw/firmware), PC 프로그램 (sw/host), 문서 (docs)

### AI-DLC 프로필

미정

### 로드맵 단계

P5 FPGA 스트리밍

### 참고 자료

- 바탕: ICD v1.1(PR #6, `a3b73d0`), v1.0 `docs/ICD/SDR_ICD_v1.0.xlsx`(`4427561`), Issue #5
- 읽어 본 코드(main `0e0ad1d`, 2026-12-06 `aa2e848`에서 다시 확인): `sw/board/sdr_server.c`(`recv_command`, 모르는 type에 −ENOSYS), `sw/board/sdr.h`, `vivado_project/sdr/vitis/sdr/src/icd_server.c`(`process_input`, `handle_command`), `icd_protocol.h`
- TCP 링 정체 기록: `vivado_project/sdr/vitis/sdr/README.md`의 "Headless 약 101 MB/s에서 ring full이 난 결과와 캐시 변경"
- 비슷한 사례: [UHD Transport Notes](https://uhd.readthedocs.io/en/latest/page_transport.html) (네트워크 USRP의 UDP 전송과 소켓 버퍼 권장)
- 제안한 쪽의 확인: 개인 연습 저장소의 Python 모의 보드(TRANSPORT를 모름)에 TRANSPORT를 보내 ACK(−38)을 받고, 이어 TCP로 CONFIG, START, STOP이 정상 진행함을 확인(PC 안, 합성 입력, 팀 보드 아님)
- 제안한 쪽의 중간 결과: 젯슨 수신기 쪽을 초안대로 구현해 PC의 시험용 송신기로 시험함(초안 14절. 젯슨 Nano에서 1 MS/s 1채널 손실 0, 2 MS/s 2채널은 소켓 버퍼 넘침으로 손실). MATLAB 가상 보드의 UDP 송신은 다음에 구현해 결과를 덧붙임
