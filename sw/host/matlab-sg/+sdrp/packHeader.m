function bytes = packHeader(msgType, seq, payloadLen)
% sdrp.packHeader  공통 헤더 16바이트를 만든다(리틀 엔디언).
%   seq는 2^32에서 0으로 돌아간다.
arguments
    msgType (1,1) {mustBeInteger, mustBeInRange(msgType, 0, 255)}
    seq (1,1) {mustBeInteger, mustBeNonnegative}
    payloadLen (1,1) {mustBeInteger, mustBeInRange(payloadLen, 0, 4294967295)}
end
bytes = [typecast(sdrp.Type.Magic, 'uint8'), sdrp.Type.Version, uint8(msgType), ...
    uint8([0 0]), typecast(uint32(mod(double(seq), 2^32)), 'uint8'), ...
    typecast(uint32(payloadLen), 'uint8')];
end
