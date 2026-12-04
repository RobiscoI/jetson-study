classdef FailingSignalSource < SignalSource
    % FailingSignalSource  시험용 신호원(tSgApp "오류가 나도 계속"). 시험 클래스가 아니다.
    %   tests/에 두면 runtests('tests')가 시험인지 읽으려다 경고를 내므로 tests/helpers/에 둔다.
    %   FailCount가 0보다 큰 동안 step()이 FailingSignalSource:boom 오류를 내고 FailCount를 하나 줄인다.
    %   Inf이면 늘 오류를 낸다. 0이면 SignalSource와 같다.

    properties
        FailCount (1,1) double {mustBeNonnegative} = 0
    end

    methods
        function obj = FailingSignalSource(settings)
            obj@SignalSource(settings);
        end

        function iq = step(obj, n)
            if obj.FailCount > 0
                obj.FailCount = obj.FailCount - 1;
                error("FailingSignalSource:boom", "시험용 신호원이 일부러 낸 오류");
            end
            iq = step@SignalSource(obj, n);
        end
    end
end
