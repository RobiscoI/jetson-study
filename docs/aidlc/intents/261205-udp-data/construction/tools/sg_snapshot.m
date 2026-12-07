function s = sg_snapshot(app, stem)
% 261205-udp-data 3.5·4.2 측정용 도구(제품 코드 아님, 3.5 질문 Q6 A). SG 상태 칸의 값(statusSnapshot)을 JSON으로 남긴다.
%   s = sg_snapshot(app, "output/run-092/sg-t4")   % -> sg-t4.json
% 창 그림은 MATLAB 밖에서 sg_window_shot.ps1로 찍는다. exportapp는 MATLAB을 약 0.5초 멈춰 UDP로 보내던 SG가
% 건너뛰었다(2026-12-07 PC 안 도구 확인). statusSnapshot도 상태 칸을 한 번 다시 쓰므로(0.07-0.18초 걸린 적 있음)
% 건너뜀을 보는 회차에서는 전송이 끝난 뒤에 부른다. 끝난 뒤에도 Notes에 "전송 끝" 알림(데이터그램 수, 건너뜀)이 남는다.
arguments
    app (1,1) SgApp
    stem (1,1) string
end
s = app.statusSnapshot();
fid = fopen(stem + ".json", "w", "n", "UTF-8");
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, "%s", jsonencode(s, PrettyPrint=true));
fprintf("SG 상태: %s | %s | %s (%s)\n", s.State, s.DataPathText, s.UdpText, stem);
end
