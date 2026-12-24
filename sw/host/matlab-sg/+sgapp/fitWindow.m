function pos = fitWindow(want, screen)
% sgapp.fitWindow  SG 창의 위치 [x y w h]를 주 화면 안에 들어오게 정한다(작업 261224-ui-review sg-window).
%   sgapp.fitWindow([100 60 900 900], [1 1 1920 1080])   [100 60 900 900] (그대로)
%   sgapp.fitWindow([100 60 900 900], [1 1 1536 864])    [100 50 900 774] (1920x1080 화면, 배율 125 %)
%   want: 원하는 위치. screen: get(groot, "ScreenSize")의 값 [1 1 폭 높이]. 둘 다 MATLAB의 화소 단위(화면 배율이
%   반영된 값)이고 y는 화면 아래에서 잰다.
%   아래에는 작업 표시줄(Windows, 배율이 반영된 단위로 48), 위에는 창의 제목 줄이 들어갈 자리를 남긴다. 작업
%   표시줄이 옆이나 위에 있는 화면, 둘째 화면은 다루지 않는다.
arguments
    want (1,4) double
    screen (1,4) double
end
bottom = 50;    % 화면 아래에서 창의 아래 끝까지 남길 높이(작업 표시줄)
top = 40;       % 창의 위 끝(내용)에서 화면 위까지 남길 높이(제목 줄과 틈)
side = 10;      % 화면 왼쪽·오른쪽에 남길 폭
w = max(1, min(want(3), screen(3) - 2 * side));
h = max(1, min(want(4), screen(4) - bottom - top));
x = max(side, min(want(1), screen(3) - side - w));
y = max(bottom, min(want(2), screen(4) - top - h));
pos = [x y w h];
end
