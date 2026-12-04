classdef tSgSettings < matlab.unittest.TestCase
    % SgSettings 시험: 기본값, 항목별 경계값과 바로 바깥 값, 정수 검사, 간격 반올림, Changed 이벤트.

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
        end
    end

    properties (TestParameter)
        % 항목, 받는 경계값, 바로 바깥 값(받지 않음)
        bounds = struct( ...
            'RfHz',           {{"RfHz", [70e6, 6e9], [70e6 - 1, 6e9 + 1]}}, ...
            'LevelDbfs',      {{"LevelDbfs", [-90, 0], [-90.1, 0.1]}}, ...
            'SymbolRate',     {{"SymbolRate", [1e3, 1e6], [999, 1e6 + 1]}}, ...
            'Rolloff',        {{"Rolloff", [0.1, 1], [0.09, 1.01]}}, ...
            'ModFreqHz',      {{"ModFreqHz", [1, 1e5], [0, 1e5 + 1]}}, ...
            'AmDepthPercent', {{"AmDepthPercent", [0, 100], [-1, 101]}}, ...
            'FmDeviationHz',  {{"FmDeviationHz", [1, 1e5], [0, 1e5 + 1]}}, ...
            'SnrDb',          {{"SnrDb", [-20, 60], [-20.1, 60.1]}})
        integerOnly = {"RfHz", "SymbolRate", "ModFreqHz", "FmDeviationHz"}
    end

    methods (Test)
        function defaults(tc)
            s = SgSettings();
            v = s.snapshot();
            tc.verifyEqual(v, struct('RfOn', false, 'Waveform', "cw", 'RfHz', 915100000, ...
                'LevelDbfs', -10, 'Modulation', "qpsk", 'SymbolRate', 100000, 'Rolloff', 0.35, ...
                'ModFreqHz', 1000, 'AmDepthPercent', 50, 'FmDeviationHz', 5000, 'NoiseOn', false, ...
                'SnrDb', 20));
        end

        function boundariesAcceptedAndOutsideRejected(tc, bounds)
            [name, inside, outside] = bounds{:};
            s = SgSettings();
            for v = inside
                s.(name) = v;
                tc.verifyEqual(s.(name), v, sprintf('%s = %g', name, v));
            end
            for v = outside
                before = s.(name);
                tc.verifyError(@() setfield(s, name, v), 'SgSettings:range', sprintf('%s = %g', name, v)); %#ok<SFLD>
                tc.verifyEqual(s.(name), before, '거절한 값이 들어감');
            end
        end

        function nonIntegerFrequencyRejected(tc, integerOnly)
            s = SgSettings();
            before = s.(integerOnly);
            tc.verifyError(@() setfield(s, integerOnly, before + 0.5), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyEqual(s.(integerOnly), before);
        end

        function stepRounding(tc)
            s = SgSettings();
            s.LevelDbfs = -10.04;
            tc.verifyEqual(s.LevelDbfs, -10);
            s.LevelDbfs = -10.06;
            tc.verifyEqual(s.LevelDbfs, -10.1);
            s.LevelDbfs = -90.04;                 % 반올림하면 경계 안
            tc.verifyEqual(s.LevelDbfs, -90);
            s.Rolloff = 0.354;
            tc.verifyEqual(s.Rolloff, 0.35);
            s.AmDepthPercent = 49.6;
            tc.verifyEqual(s.AmDepthPercent, 50);
            s.SnrDb = 19.96;
            tc.verifyEqual(s.SnrDb, 20);
            s.RfHz = 915.1e6;                     % 정수이면 소수점 표기도 받는다
            tc.verifyEqual(s.RfHz, 915100000);
        end

        function badTypesRejected(tc)
            s = SgSettings();
            for v = {NaN, Inf, [1 2], "915e6", 1 + 1i, []}
                tc.verifyError(@() setfield(s, 'LevelDbfs', v{1}), 'SgSettings:range'); %#ok<SFLD>
            end
            tc.verifyEqual(s.LevelDbfs, -10);
            tc.verifyError(@() setfield(s, 'RfOn', 2), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyError(@() setfield(s, 'RfOn', "on"), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyError(@() setfield(s, 'NoiseOn', [true false]), 'SgSettings:range'); %#ok<SFLD>
            s.RfOn = 1;
            tc.verifyEqual(s.RfOn, true);
            s.NoiseOn = true;
            tc.verifyEqual(s.NoiseOn, true);
        end

        function choices(tc)
            s = SgSettings();
            for w = SgSettings.Waveforms
                s.Waveform = upper(w);            % 대소문자를 가리지 않는다
                tc.verifyEqual(s.Waveform, w);
            end
            s.Modulation = '16QAM';               % char도 받는다
            tc.verifyEqual(s.Modulation, "16qam");
            tc.verifyError(@() setfield(s, 'Waveform', "ofdm"), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyError(@() setfield(s, 'Modulation', "256qam"), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyError(@() setfield(s, 'Modulation', 4), 'SgSettings:range'); %#ok<SFLD>
            tc.verifyEqual(s.Modulation, "16qam");
        end

        function errorMessageNamesItemAndValue(tc)
            s = SgSettings();
            try
                s.RfHz = 50e6;
                tc.verifyFail('오류가 나야 함');
            catch err
                tc.verifyEqual(err.identifier, 'SgSettings:range');
                tc.verifySubstring(err.message, 'RF 주파수');
                tc.verifySubstring(err.message, '70000000');
                tc.verifySubstring(err.message, '50000000');
            end
        end

        function changedEventOncePerRealChange(tc)
            s = SgSettings();
            count = 0;
            listener = addlistener(s, 'Changed', @(~, ~) increment()); %#ok<NASGU>
            s.RfHz = 915200000;
            tc.verifyEqual(count, 1);
            s.RfHz = 915200000;                   % 같은 값: 이벤트 없음
            tc.verifyEqual(count, 1);
            try %#ok<TRYNC>
                s.RfHz = 1;                       % 거절: 이벤트 없음
            end
            tc.verifyEqual(count, 1);
            s.LevelDbfs = -10.04;                 % 반올림하면 같은 값(-10): 이벤트 없음
            tc.verifyEqual(count, 1);
            s.RfOn = true;
            s.Waveform = "fm";
            tc.verifyEqual(count, 3);

            function increment()
                count = count + 1;
            end
        end
    end
end
