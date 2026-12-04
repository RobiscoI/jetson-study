classdef SgSettings < handle
    % SgSettings  MATLAB SG의 설정 객체. 화면(sg-app), 원격 명령(sg-scpi), 신호 생성기(SignalSource)가 함께 쓴다.
    %
    %   s = SgSettings();
    %   s.RfHz = 915.1e6;                       범위를 벗어나면 오류(SgSettings:range)가 나고 값은 그대로다
    %   addlistener(s, "Changed", @(~, ~) ...)  값이 실제로 바뀔 때마다 한 번
    %   v = s.snapshot();                       모든 값을 구조체로
    %
    % 범위는 Limits에 있다(sg-signals 설계 Q1). 간격이 1인 정수 항목(주파수, 심볼률)은 정수가 아니면
    % 거절한다(위상을 정수 연산으로 계산하기 때문). 0.1 dB, 0.01, 1 % 간격 항목은 가장 가까운 간격 값으로
    % 반올림해 저장한다. 출력 크기는 신호의 평균 전력이다(잡음을 더해도 신호 기준, Q2).

    events
        Changed
    end

    properties (Constant)
        Waveforms = ["cw" "digital" "am" "fm" "noise"]
        Modulations = ["bpsk" "qpsk" "8psk" "16qam" "64qam"]
        % min, max, step(1이고 integer이면 정수만), integer, 이름, 단위
        Limits = struct( ...
            'RfHz',           struct('min', 70e6, 'max', 6e9, 'step', 1,    'integer', true,  'label', "RF 주파수",      'unit', "Hz"), ...
            'LevelDbfs',      struct('min', -90,  'max', 0,   'step', 0.1,  'integer', false, 'label', "출력 크기",      'unit', "dBFS"), ...
            'SymbolRate',     struct('min', 1e3,  'max', 1e6, 'step', 1,    'integer', true,  'label', "심볼률",         'unit', "sym/s"), ...
            'Rolloff',        struct('min', 0.1,  'max', 1,   'step', 0.01, 'integer', false, 'label', "롤오프",         'unit', ""), ...
            'ModFreqHz',      struct('min', 1,    'max', 1e5, 'step', 1,    'integer', true,  'label', "변조 주파수",    'unit', "Hz"), ...
            'AmDepthPercent', struct('min', 0,    'max', 100, 'step', 1,    'integer', false, 'label', "AM 변조도",      'unit', "%"), ...
            'FmDeviationHz',  struct('min', 1,    'max', 1e5, 'step', 1,    'integer', true,  'label', "FM 주파수 편이", 'unit', "Hz"), ...
            'SnrDb',          struct('min', -20,  'max', 60,  'step', 0.1,  'integer', false, 'label', "SNR",            'unit', "dB"))
    end

    properties
        RfOn = false                 % RF 출력. 계측기 SG처럼 꺼진 채 시작한다
        Waveform = "cw"              % "cw" | "digital" | "am" | "fm" | "noise"
        RfHz = 915100000
        LevelDbfs = -10
        Modulation = "qpsk"          % "bpsk" | "qpsk" | "8psk" | "16qam" | "64qam"
        SymbolRate = 100000
        Rolloff = 0.35
        ModFreqHz = 1000             % AM과 FM이 함께 쓴다
        AmDepthPercent = 50
        FmDeviationHz = 5000
        NoiseOn = false              % 신호에 잡음을 더한다(잡음만 내보낼 때는 쓰지 않음)
        SnrDb = 20
    end

    methods
        function v = snapshot(obj)
            % 모든 설정을 구조체로 돌려준다. SignalSource가 step()마다 한 번 읽는다.
            v = struct('RfOn', obj.RfOn, 'Waveform', obj.Waveform, 'RfHz', obj.RfHz, ...
                'LevelDbfs', obj.LevelDbfs, 'Modulation', obj.Modulation, 'SymbolRate', obj.SymbolRate, ...
                'Rolloff', obj.Rolloff, 'ModFreqHz', obj.ModFreqHz, 'AmDepthPercent', obj.AmDepthPercent, ...
                'FmDeviationHz', obj.FmDeviationHz, 'NoiseOn', obj.NoiseOn, 'SnrDb', obj.SnrDb);
        end

        function set.RfOn(obj, v)
            v = SgSettings.checkLogical("RF 출력", v);
            changed = ~isequal(obj.RfOn, v);
            obj.RfOn = v;
            obj.announce(changed);
        end

        function set.NoiseOn(obj, v)
            v = SgSettings.checkLogical("잡음 더하기", v);
            changed = ~isequal(obj.NoiseOn, v);
            obj.NoiseOn = v;
            obj.announce(changed);
        end

        function set.Waveform(obj, v)
            v = SgSettings.checkChoice("신호 종류", v, SgSettings.Waveforms);
            changed = ~isequal(obj.Waveform, v);
            obj.Waveform = v;
            obj.announce(changed);
        end

        function set.Modulation(obj, v)
            v = SgSettings.checkChoice("변조 방식", v, SgSettings.Modulations);
            changed = ~isequal(obj.Modulation, v);
            obj.Modulation = v;
            obj.announce(changed);
        end

        function set.RfHz(obj, v)
            v = SgSettings.checkNumber("RfHz", v);
            changed = ~isequal(obj.RfHz, v);
            obj.RfHz = v;
            obj.announce(changed);
        end

        function set.LevelDbfs(obj, v)
            v = SgSettings.checkNumber("LevelDbfs", v);
            changed = ~isequal(obj.LevelDbfs, v);
            obj.LevelDbfs = v;
            obj.announce(changed);
        end

        function set.SymbolRate(obj, v)
            v = SgSettings.checkNumber("SymbolRate", v);
            changed = ~isequal(obj.SymbolRate, v);
            obj.SymbolRate = v;
            obj.announce(changed);
        end

        function set.Rolloff(obj, v)
            v = SgSettings.checkNumber("Rolloff", v);
            changed = ~isequal(obj.Rolloff, v);
            obj.Rolloff = v;
            obj.announce(changed);
        end

        function set.ModFreqHz(obj, v)
            v = SgSettings.checkNumber("ModFreqHz", v);
            changed = ~isequal(obj.ModFreqHz, v);
            obj.ModFreqHz = v;
            obj.announce(changed);
        end

        function set.AmDepthPercent(obj, v)
            v = SgSettings.checkNumber("AmDepthPercent", v);
            changed = ~isequal(obj.AmDepthPercent, v);
            obj.AmDepthPercent = v;
            obj.announce(changed);
        end

        function set.FmDeviationHz(obj, v)
            v = SgSettings.checkNumber("FmDeviationHz", v);
            changed = ~isequal(obj.FmDeviationHz, v);
            obj.FmDeviationHz = v;
            obj.announce(changed);
        end

        function set.SnrDb(obj, v)
            v = SgSettings.checkNumber("SnrDb", v);
            changed = ~isequal(obj.SnrDb, v);
            obj.SnrDb = v;
            obj.announce(changed);
        end
    end

    methods (Access = private)
        function announce(obj, changed)
            if changed
                notify(obj, "Changed");
            end
        end
    end

    methods (Static, Access = private)
        function v = checkNumber(name, v)
            limit = SgSettings.Limits.(name);
            given = SgSettings.describe(v);
            if ~(isnumeric(v) || islogical(v)) || ~isscalar(v) || ~isreal(v) || ~isfinite(v)
                SgSettings.fail("%s: 실수 하나여야 합니다(넣은 값: %s)", limit.label, given);
            end
            v = double(v);
            if limit.integer
                if v ~= round(v)
                    SgSettings.fail("%s: 정수 %s만 받습니다(넣은 값: %s)", limit.label, limit.unit, given);
                end
            else
                k = round(1 / limit.step);
                v = round(v * k) / k;          % 간격 값으로 반올림(예: -10.04 -> -10.0)
            end
            if v < limit.min || v > limit.max
                SgSettings.fail("%s: %s–%s %s 범위만 받습니다(넣은 값: %s)", limit.label, ...
                    string(limit.min), string(limit.max), limit.unit, given);
            end
        end

        function v = checkLogical(label, v)
            if ~isscalar(v) || ~(islogical(v) || (isnumeric(v) && isreal(v) && (v == 0 || v == 1)))
                SgSettings.fail("%s: true/false(또는 1/0)만 받습니다(넣은 값: %s)", label, SgSettings.describe(v));
            end
            v = logical(v);
        end

        function v = checkChoice(label, v, choices)
            if ~((isstring(v) && isscalar(v)) || (ischar(v) && isrow(v)))
                SgSettings.fail("%s: 글자 하나여야 합니다(넣은 값: %s)", label, SgSettings.describe(v));
            end
            v = lower(string(v));
            if ~any(v == choices)
                SgSettings.fail("%s: %s 중 하나만 받습니다(넣은 값: %s)", label, strjoin(choices, ", "), v);
            end
        end

        function text = describe(v)
            % 오류 메시지에 넣을 '넣은 값'의 글자. NaN, 빈 값, 배열, 복소수도 글자로 바꾼다.
            try
                if isnumeric(v) || islogical(v)
                    text = string(mat2str(v, 12));
                elseif isstring(v) || ischar(v)
                    text = strjoin(string(v), " ");
                else
                    text = "(" + class(v) + ")";
                end
            catch
                text = "(" + class(v) + ")";
            end
            if ~isscalar(text) || ismissing(text) || strlength(text) == 0
                text = "(빈 값)";
            end
        end

        function fail(varargin)
            throwAsCaller(MException("SgSettings:range", varargin{:}));
        end
    end
end
