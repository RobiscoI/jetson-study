classdef StatusRequest < handle
    % sgapp.StatusRequest  SgApp.statusSnapshot()이 SG의 timer에 상태를 부탁하는 상자 하나.
    %
    % 부른 쪽이 만들어 SgApp에 걸고(Next로 먼저 기다리던 상자에 이음), timer가 한 번만 채운 뒤 Done을 켠다. 부른 쪽은 Done이
    % 켜진 뒤에만 Value와 Error를 읽는다. 그 뒤로 timer는 이 상자를 만지지 않으므로 읽는 중에 값이 바뀌지 않는다.
    % 설계: docs/aidlc/intents/261230-sg-matlab-crash/construction/sg-safe-read/design.md

    properties
        Value = []                      % SgApp.computeStatus()의 구조체
        Error = []                      % 계산이 낸 오류(MException). 없으면 []
        Done (1,1) logical = false      % 채웠는가. timer가 맨 나중에 켠다
        Next = []                       % 먼저 기다리던 StatusRequest(없으면 [])
    end
end
