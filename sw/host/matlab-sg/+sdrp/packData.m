function bytes = packData(firstSample, numCh, iq)
% sdrp.packData  DATA의 Payload(머리 16바이트 + 샘플)를 만든다.
%   iq: int16, n x (2*numCh). 열 순서는 I1 Q1 (I2 Q2). 한 행이 한 시점이다.
%   전송 순서는 시점마다 채널을 번갈아 놓는다(ICD의 I/Q 배열 규칙).
arguments
    firstSample (1,1) {mustBeInteger, mustBeNonnegative}
    numCh (1,1) {mustBeMember(numCh, [1 2])}
    iq int16
end
if size(iq, 2) ~= 2 * numCh
    error('sdrp:badShape', 'iq의 열 수는 %d여야 합니다.', 2 * numCh);
end
n = size(iq, 1);
bytes = [typecast(uint64(firstSample), 'uint8'), typecast(uint16(numCh), 'uint8'), ...
    typecast(sdrp.Type.FormatCi16, 'uint8'), typecast(uint32(n), 'uint8'), ...
    typecast(reshape(iq.', 1, []), 'uint8')];
end
