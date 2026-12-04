function text = rfText(rfOn, status)
% sgapp.rfText  상태 칸의 RF 출력 글자.
%   rfOn    SgSettings.RfOn
%   status  전송 중이면 SignalSource.Status, 아니면 [](대역과 심볼률은 START 뒤에만 판단한다)
%   "꺼짐" | "켜짐" | "켜짐(출력 0: 대역 밖)" | "켜짐(출력 0: 심볼률 불일치)"
arguments
    rfOn (1,1) logical
    status = []
end
if ~rfOn
    text = "꺼짐";
elseif ~isempty(status) && status.OutOfBand
    text = "켜짐(출력 0: 대역 밖)";
elseif ~isempty(status) && status.RateMismatch
    text = "켜짐(출력 0: 심볼률 불일치)";
else
    text = "켜짐";
end
end
