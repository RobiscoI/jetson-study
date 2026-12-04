classdef Status
    % sdrp.Status  ACK의 status 값(SDR ICD v1.0). 0은 성공, 음수는 오류.

    properties (Constant)
        Ok = int32(0)
        Eio = int32(-5)
        Einval = int32(-22)
        Enosys = int32(-38)
    end
end
