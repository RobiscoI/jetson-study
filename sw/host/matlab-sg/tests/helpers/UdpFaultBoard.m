classdef UdpFaultBoard < VirtualBoard
    % UdpFaultBoard  시험용 가상 보드: UDP 송신에 오류를 넣고, UDP DATA seq의 시작 값을 바꾼다.
    %
    %   b = UdpFaultBoard(source, address, port)
    %   b.FailAt = [3 4]; b.FailCode = 10035;   % 3번째, 4번째 데이터그램을 보내려 할 때 그 오류 번호를 낸다
    %   b.setSeqStart(2^32 - 3)                 % 다음 START부터 UDP DATA seq를 이 값부터 센다
    %
    % 오류를 낸 차례는 보내지 않는다(VirtualBoard.udpSendBatch를 부르지 않음). 셈(Attempts)은 보드가 만든 뒤로
    % 데이터그램마다 센다. SentAfterEnd는 전송 중(State "streaming")이 아닐 때 보내려 한 데이터그램 수다. ACK(STOP)은
    % 전송을 끝낸 뒤(State "ready")에 나가므로, 이 값이 0이면 ACK(STOP) 뒤에 보낸 DATA가 없다(U11, FR-08).

    properties
        FailAt (1,:) double = []
        FailCode (1,1) double = 10035
    end

    properties (SetAccess = private)
        Attempts (1,1) double = 0
        SentAfterEnd (1,1) double = 0
    end

    methods
        function obj = UdpFaultBoard(source, address, port)
            obj@VirtualBoard(source, address, port);
        end

        function setSeqStart(obj, value)
            obj.UdpSeqStart = value;
        end
    end

    methods (Access = protected)
        function [sent, code, text] = udpSendBatch(obj, data, offset, msgBytes, count)
            % 데이터그램 하나씩 보내며 정한 차례에 오류를 낸다.
            sent = 0;
            code = 0;
            text = "";
            for k = 0:count - 1
                obj.Attempts = obj.Attempts + 1;
                if obj.State ~= "streaming"
                    obj.SentAfterEnd = obj.SentAfterEnd + 1;
                end
                if any(obj.Attempts == obj.FailAt)
                    code = obj.FailCode;
                    text = sprintf("시험이 넣은 오류 %d", obj.FailCode);
                    return
                end
                [n, code, text] = udpSendBatch@VirtualBoard(obj, data, offset + k * msgBytes, msgBytes, 1);
                sent = sent + n;
                if code ~= 0
                    return
                end
            end
        end
    end
end
