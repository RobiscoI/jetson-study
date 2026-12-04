function nBlocks = unpackStart(bytes)
% sdrp.unpackStart  START의 Payload 4바이트에서 n_blocks를 읽는다. 0은 STOP까지 계속.
if ~isa(bytes, 'uint8') || numel(bytes) ~= sdrp.Type.StartSize
    error('sdrp:badLength', 'START의 Payload는 uint8 %d개여야 합니다.', sdrp.Type.StartSize);
end
nBlocks = double(typecast(reshape(bytes, 1, []), 'uint32'));
end
