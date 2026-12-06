classdef SignalSource < handle
    % SignalSource  SgSettings대로 int16 I/Q를 만드는 신호 생성기. VirtualBoard의 신호원 약속을 따른다.
    %
    %   settings = SgSettings();  settings.RfOn = true;
    %   src = SignalSource(settings)            Seed 기본값 1
    %   src = SignalSource(settings, Seed=7)
    %   src.reset(fcHz, fsHz)                   수신 설정을 받고 샘플 번호, 난수, 디지털 변조를 처음으로
    %   iq = src.step(n)                        다음 n개. int16, n x 2 (I, Q)
    %   src.skip(n)                             n개를 만들지 않고 건너뜀(UDP 모드. 아래 "건너뛰기")
    %   src.Status                              출력 상태(구조체)
    %
    % 순서(sg-signals 설계 3.1):
    %   1. 기저대역 b[n] (평균 전력 1): CW | 디지털 변조(RRC) | AM | FM | 잡음만
    %   2. NoiseOn이고 잡음만이 아니면 b + 10^(-SNR/20) * w     (출력 크기는 신호의 전력)
    %   3. x exp(j*2*pi*(RF - fc)*n/fs)                         (위상은 샘플 번호에서 정수 연산으로)
    %   4. x 32767*10^(크기/20), 반올림, I와 Q를 따로 +-32767로 자름(자른 샘플 수를 셈)
    %   5. RF 꺼짐 | 대역 밖 | 심볼률 불일치이면 0
    % n은 START 뒤의 샘플 번호(first_sample 기준)다. 1-2단계는 출력이 0일 때도 계속 계산해,
    % 다시 켜면 계속 켜 두었을 때와 같은 신호가 이어진다(심볼률 불일치일 때 디지털 변조는 제외).
    % 설정은 step()을 시작할 때 한 번 읽는다. 바뀐 값은 그 블록의 첫 샘플부터 적용된다.
    %
    % 난수: 디지털 변조의 데이터는 RandStream("mt19937ar", Seed=Seed), 잡음은 Seed+1을 쓴다.
    % 잡음은 샘플마다 I, Q 순서로 뽑는다(randn(stream, 2, n)). reset()마다 같은 씨앗으로 다시 만든다.
    %
    % 건너뛰기(skip): 가상 보드가 UDP 모드에서 밀려 건너뛸 때 부른다(작업 261205 sg-udp 구현 질문 Q3 A). 샘플 번호를
    % 옮기고 디지털 변조의 건너뛴 심볼도 차례대로 뽑아 버려서, 그 뒤의 샘플은 건너뛰지 않았을 때와 같은 번호의 값이다
    % (실제 보드에서 샘플을 잃은 것과 같음). 잡음의 난수는 건너뛰지 않는다.

    properties (Constant)
        FullScale = 32767
    end

    properties (SetAccess = private)
        Settings                        % SgSettings
        Seed (1,1) double
        FcHz (1,1) double = 915000000
        FsHz (1,1) double = 1000000
        NextSample (1,1) double = 0     % 다음에 만들 샘플 번호(START부터 센다)
        Status (1,1) struct
    end

    properties (Access = private)
        DataStream
        NoiseStream
        Modulator = []                  % DigitalModulator. 디지털 변조가 아니면 비어 있음
        ClippedTotal (1,1) double = 0
        LastClipSample (1,1) double = NaN
    end

    methods
        function obj = SignalSource(settings, options)
            arguments
                settings (1,1) SgSettings
                options.Seed (1,1) double {mustBeInteger, mustBeNonnegative} = 1
            end
            obj.Settings = settings;
            obj.Seed = options.Seed;
            obj.reset(obj.FcHz, obj.FsHz);
        end

        function reset(obj, fcHz, fsHz, firstSample)
            % 수신 설정을 바꾸고 샘플 번호, 난수, 디지털 변조, 클리핑 통계를 처음으로 되돌린다.
            % firstSample은 시험용(기본 0).
            arguments
                obj
                fcHz (1,1) double {mustBeInteger, mustBeNonnegative}
                fsHz (1,1) double {mustBeInteger, mustBePositive}
                firstSample (1,1) double {mustBeInteger, mustBeNonnegative} = 0
            end
            obj.FcHz = fcHz;
            obj.FsHz = fsHz;
            obj.NextSample = firstSample;
            obj.DataStream = RandStream("mt19937ar", "Seed", obj.Seed);
            obj.NoiseStream = RandStream("mt19937ar", "Seed", obj.Seed + 1);
            obj.Modulator = [];
            obj.ClippedTotal = 0;
            obj.LastClipSample = NaN;
            obj.updateStatus(obj.Settings.snapshot(), 0);
        end

        function iq = step(obj, n)
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            s = obj.Settings.snapshot();
            [active, mismatch, offset] = obj.judge(s);
            index = obj.NextSample + (0:n-1).';

            % 1. 기저대역
            if s.Waveform ~= "digital"
                obj.Modulator = [];             % 다시 디지털 변조로 바꾸면 새로 시작한다
            end
            switch s.Waveform
                case "cw"
                    b = complex(ones(n, 1));
                case "digital"
                    if mismatch
                        obj.Modulator = [];
                        b = complex(zeros(n, 1));
                    else
                        b = obj.modulatorFor(s).generate(n);
                    end
                case "am"
                    m = s.AmDepthPercent / 100;
                    b = complex((1 + m * cos(2 * pi * sgsig.turns(s.ModFreqHz, index, obj.FsHz))) ...
                        / sqrt(1 + m^2 / 2));
                case "fm"
                    beta = s.FmDeviationHz / s.ModFreqHz;
                    b = exp(1i * beta * sin(2 * pi * sgsig.turns(s.ModFreqHz, index, obj.FsHz)));
                case "noise"
                    b = obj.noise(n);
            end
            % 2. 잡음 (출력 크기는 신호의 전력)
            if s.NoiseOn && s.Waveform ~= "noise"
                b = b + 10^(-s.SnrDb / 20) * obj.noise(n);
            end

            clipped = 0;
            if active
                % 3. 위치 옮기기
                b = b .* exp(1i * 2 * pi * sgsig.turns(offset, index, obj.FsHz));
                % 4. 크기, 반올림, 자르기
                value = round(obj.FullScale * 10^(s.LevelDbfs / 20) * [real(b), imag(b)]);
                over = any(abs(value) > obj.FullScale, 2);
                clipped = nnz(over);
                if clipped > 0
                    obj.ClippedTotal = obj.ClippedTotal + clipped;
                    obj.LastClipSample = index(find(over, 1, "last"));
                    value = max(min(value, obj.FullScale), -obj.FullScale);
                end
                iq = int16(value);
            else
                % 5. 내보내지 않음
                iq = zeros(n, 2, "int16");
            end
            obj.NextSample = obj.NextSample + n;
            obj.updateStatus(s, clipped);
        end

        function skip(obj, n)
            % n개를 만들지 않고 샘플 번호만 옮긴다(UDP 모드의 건너뜀, 작업 261205 sg-udp 구현 질문 Q3 A). 그 뒤 step()은
            % 건너뛰지 않고 만들었을 때와 같은 번호의 값을 낸다: 위치, AM, FM은 샘플 번호로 계산하고 디지털 변조는 건너뛴
            % 심볼의 데이터도 차례대로 뽑아 버린다. 잡음은 샘플 번호와 묶이지 않아 그 난수는 건너뛰지 않는다.
            % 클리핑 통계와 Status는 다음 step()에서 바뀐다.
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            s = obj.Settings.snapshot();
            [~, mismatch] = obj.judge(s);
            if s.Waveform == "digital" && ~mismatch
                obj.modulatorFor(s).skip(n);
            else
                obj.Modulator = [];             % step()과 같이: 디지털 변조가 아니거나 불일치이면 새로 시작한다
            end
            obj.NextSample = obj.NextSample + n;
        end
    end

    methods (Access = private)
        function [active, mismatch, offset, inBand] = judge(obj, s)
            % 5단계의 판단: 내보낼지, 심볼률 불일치인지, 위치(RF - fc), 대역 안인지.
            offset = s.RfHz - obj.FcHz;
            inBand = offset >= -obj.FsHz / 2 && offset < obj.FsHz / 2;
            mismatch = false;
            if s.Waveform == "digital"
                sps = obj.FsHz / s.SymbolRate;
                mismatch = sps ~= round(sps) || sps < 2;
            end
            active = s.RfOn && inBand && ~mismatch;
        end

        function m = modulatorFor(obj, s)
            % 지금 설정의 디지털 변조기. 없거나 설정이 바뀌었으면 지금 샘플 번호에서 새로 시작한다.
            sps = obj.FsHz / s.SymbolRate;
            if isempty(obj.Modulator) || ~obj.Modulator.matches(s.Modulation, sps, s.Rolloff)
                obj.Modulator = DigitalModulator(s.Modulation, sps, s.Rolloff, obj.DataStream, obj.NextSample);
            end
            m = obj.Modulator;
        end

        function w = noise(obj, n)
            % 평균 전력 1인 복소 가우스 잡음. 샘플마다 I, Q 순서로 뽑는다.
            g = randn(obj.NoiseStream, 2, n);
            w = complex(g(1, :).', g(2, :).') / sqrt(2);
        end

        function updateStatus(obj, s, clippedLast)
            [active, mismatch, offset, inBand] = obj.judge(s);
            sps = NaN;
            if s.Waveform == "digital"
                sps = obj.FsHz / s.SymbolRate;
            end
            obj.Status = struct('Active', active, ...
                'OutOfBand', ~inBand, ...
                'RateMismatch', mismatch, 'Sps', sps, 'OffsetHz', offset, ...
                'ClippedLast', clippedLast, 'ClippedTotal', obj.ClippedTotal, ...
                'LastClipSample', obj.LastClipSample, 'NextSample', obj.NextSample);
        end
    end
end
