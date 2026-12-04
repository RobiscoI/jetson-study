function bytes = packDataStream(firstSeq, firstSample, numCh, pktSamples, iq)
% sdrp.packDataStream  DATA 메시지 여러 개(헤더 포함)를 한 번에 만든다.
%   iq: int16, (k*pktSamples) x (2*numCh). k개의 DATA 메시지를 이어 붙인 uint8 행 벡터를 돌려준다.
%   결과는 메시지마다 packHeader와 packData를 불러 이어 붙인 것과 같다(단위 시험으로 확인).
%   메시지 수가 많을 때 반복문 없이 만들기 위한 함수다.
arguments
    firstSeq (1,1) {mustBeInteger, mustBeNonnegative}
    firstSample (1,1) {mustBeInteger, mustBeNonnegative}
    numCh (1,1) {mustBeMember(numCh, [1 2])}
    pktSamples (1,1) {mustBeInteger, mustBePositive}
    iq int16
end
if size(iq, 2) ~= 2 * numCh || mod(size(iq, 1), pktSamples) ~= 0
    error('sdrp:badShape', 'iq는 (k*pktSamples) x %d여야 합니다.', 2 * numCh);
end
k = size(iq, 1) / pktSamples;
bodyLen = pktSamples * numCh * 4;
payloadLen = sdrp.Type.DataHeadSize + bodyLen;
index = 0:k-1;
head = zeros(sdrp.Type.HeaderSize + sdrp.Type.DataHeadSize, k, 'uint8');
head(1:4, :) = repmat(typecast(sdrp.Type.Magic, 'uint8').', 1, k);
head(5, :) = sdrp.Type.Version;
head(6, :) = sdrp.Type.Data;
head(9:12, :) = reshape(typecast(uint32(mod(double(firstSeq) + index, 2^32)), 'uint8'), 4, k);
head(13:16, :) = repmat(typecast(uint32(payloadLen), 'uint8').', 1, k);
head(17:24, :) = reshape(typecast(uint64(firstSample) + uint64(index * pktSamples), 'uint8'), 8, k);
head(25:26, :) = repmat(typecast(uint16(numCh), 'uint8').', 1, k);
head(27:28, :) = repmat(typecast(sdrp.Type.FormatCi16, 'uint8').', 1, k);
head(29:32, :) = repmat(typecast(uint32(pktSamples), 'uint8').', 1, k);
body = reshape(typecast(reshape(iq.', 1, []), 'uint8'), bodyLen, k);
bytes = reshape([head; body], 1, []);
end
