function header = unpackHeader(bytes)
% sdrp.unpackHeader  공통 헤더 16바이트를 읽는다.
%   header.type, header.seq, header.payloadLen (모두 double)
%   magic이나 version이 다르면 오류(sdrp:badMagic, sdrp:badVersion)를 낸다.
%   이 오류가 나면 메시지의 경계를 믿을 수 없으므로 연결을 닫아야 한다.
if ~isa(bytes, 'uint8') || numel(bytes) ~= sdrp.Type.HeaderSize
    error('sdrp:badLength', '헤더는 uint8 %d개여야 합니다.', sdrp.Type.HeaderSize);
end
bytes = reshape(bytes, 1, []);
magic = typecast(bytes(1:4), 'uint32');
if magic ~= sdrp.Type.Magic
    error('sdrp:badMagic', 'magic 0x%08X가 0x%08X와 다릅니다.', magic, sdrp.Type.Magic);
end
if bytes(5) ~= sdrp.Type.Version
    error('sdrp:badVersion', 'version %d가 %d와 다릅니다.', bytes(5), sdrp.Type.Version);
end
header.type = double(bytes(6));
header.seq = double(typecast(bytes(9:12), 'uint32'));
header.payloadLen = double(typecast(bytes(13:16), 'uint32'));
end
