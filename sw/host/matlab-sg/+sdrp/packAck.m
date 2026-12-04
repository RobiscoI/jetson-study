function bytes = packAck(cmdType, status)
% sdrp.packAck  ACK의 Payload 8바이트를 만든다(cmd_type, reserved 3바이트, status).
arguments
    cmdType (1,1) {mustBeInteger, mustBeInRange(cmdType, 0, 255)}
    status (1,1) {mustBeInteger}
end
bytes = [uint8(cmdType), uint8([0 0 0]), typecast(int32(status), 'uint8')];
end
