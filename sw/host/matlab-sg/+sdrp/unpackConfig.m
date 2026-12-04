function cfg = unpackConfig(bytes)
% sdrp.unpackConfig  CONFIG의 Payload 24바이트를 읽는다. 값은 모두 double이다.
if ~isa(bytes, 'uint8') || numel(bytes) ~= sdrp.Type.ConfigSize
    error('sdrp:badLength', 'CONFIG의 Payload는 uint8 %d개여야 합니다.', sdrp.Type.ConfigSize);
end
bytes = reshape(bytes, 1, []);
cfg.fcHz = double(typecast(bytes(1:8), 'uint64'));
cfg.fsHz = double(typecast(bytes(9:12), 'uint32'));
cfg.bwHz = double(typecast(bytes(13:16), 'uint32'));
cfg.chMask = double(bytes(17));
cfg.gainMode = double(bytes(18));
cfg.gainDb = double(typecast(bytes(19:20), 'int16'));
cfg.pktSamples = double(typecast(bytes(21:24), 'uint32'));
end
