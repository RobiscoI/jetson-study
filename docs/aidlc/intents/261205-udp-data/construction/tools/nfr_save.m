function rows = nfr_save(path)
% 261205-udp-data 4.2 측정용(제품 코드 아님, 3.5 질문 Q6 A로 이 폴더에 둠). p7_setup(이 폴더)이 모은 스트림 통계를
% p7_dump로 출력하고 JSON으로 저장한다(스트림 순서 = 회차 순서).
rows = p7_dump(false);
fid = fopen(path, "w", "n", "UTF-8");
fprintf(fid, "%s", jsonencode(rows));
fclose(fid);
end
