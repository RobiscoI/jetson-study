classdef DigitalModulator < handle
    % DigitalModulator  RRC로 펄스 성형한 디지털 변조의 기저대역(평균 전력 1).
    %
    %   m = DigitalModulator(modulation, sps, rolloff, stream, n0)
    %   b = m.generate(n)     샘플 번호 m.NextSample부터 n개. complex double n x 1
    %   m.skip(n)             n개를 만들지 않고 건너뛴다(그 뒤 generate()는 건너뛰지 않았을 때와 같은 값)
    %
    % 가상 보드의 약속(sg-signals 설계 Q3): 심볼 k의 펄스 중심이 샘플 번호 k*sps에 온다.
    %   b[n] = sqrt(sps) * sum_k a_k * h[n - k*sps]     h: 에너지 1인 RRC, 길이 Span 심볼
    % n0에서 새로 시작하면 첫 심볼 번호는 k0 = ceil(n0/sps)이고, 그 앞 Span/2개(k0-Span/2 .. k0-1)도
    % 무작위로 뽑아 두어 n0부터 평균 전력이 일정하다. 그보다 앞의 심볼은 없다(0).
    % 심볼은 stream의 randi(M) 순서로, 심볼 번호가 작은 것부터 뽑는다. 블록 크기와 무관하게 같은
    % 순서가 된다(randi를 나눠 불러도 한 번에 부른 것과 같다, 2026-12-04 MATLAB R2026b에서 확인).

    properties (Constant)
        Span = 20       % RRC 길이(심볼). 근거: sg-signals 설계 3.2
    end

    properties (SetAccess = private)
        Modulation (1,1) string
        Sps (1,1) double
        Rolloff (1,1) double
        NextSample (1,1) double     % 다음에 만들 샘플 번호
        FirstSymbol (1,1) double    % 처음 뽑은 심볼 번호(k0 - Span/2)
    end

    properties (Access = private)
        Points          % 성상점 M x 1
        Taps            % sqrt(sps) * rcosdesign(rolloff, Span, sps, "sqrt"), 열 벡터
        Half            % Span*sps/2. 탭의 가운데 위치(0부터 센 번호)
        Stream          % RandStream (SignalSource와 함께 씀)
        Symbols         % 뽑아 둔 심볼(성상점). 번호 BufferStart부터
        BufferStart (1,1) double
    end

    methods
        function obj = DigitalModulator(modulation, sps, rolloff, stream, n0)
            arguments
                modulation (1,1) string
                sps (1,1) double {mustBeInteger, mustBeGreaterThanOrEqual(sps, 2)}
                rolloff (1,1) double {mustBeInRange(rolloff, 0, 1)}
                stream (1,1) RandStream
                n0 (1,1) double {mustBeInteger, mustBeNonnegative} = 0
            end
            obj.Modulation = lower(modulation);
            obj.Sps = sps;
            obj.Rolloff = rolloff;
            obj.Points = sgsig.constellation(obj.Modulation);
            obj.Taps = sqrt(sps) * reshape(rcosdesign(rolloff, obj.Span, sps, "sqrt"), [], 1);
            obj.Half = obj.Span * sps / 2;
            obj.Stream = stream;
            obj.NextSample = n0;
            obj.FirstSymbol = ceil(n0 / sps) - obj.Span / 2;
            obj.BufferStart = obj.FirstSymbol;
            obj.Symbols = complex(zeros(0, 1));
        end

        function tf = matches(obj, modulation, sps, rolloff)
            % 같은 설정이면 true(새로 시작할 필요가 없음).
            tf = obj.Modulation == lower(string(modulation)) && obj.Sps == sps && obj.Rolloff == rolloff;
        end

        function b = generate(obj, n)
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            if n == 0
                b = complex(zeros(0, 1));
                return
            end
            n0 = obj.NextSample;
            nLast = n0 + n - 1;
            sps = obj.Sps;
            % 이 구간에 닿는 심볼: |n - k*sps| <= Half
            kLo = max(obj.FirstSymbol, ceil((n0 - obj.Half) / sps));
            kHi = floor((nLast + obj.Half) / sps);

            have = obj.BufferStart + numel(obj.Symbols) - 1;
            if kHi > have
                index = randi(obj.Stream, numel(obj.Points), kHi - have, 1);
                obj.Symbols = [obj.Symbols; obj.Points(index)];
            end
            drop = kLo - obj.BufferStart;       % 다음 블록은 kLo보다 앞선 심볼을 쓰지 않는다
            if drop > 0
                obj.Symbols(1:drop) = [];
                obj.BufferStart = kLo;
            end

            % upfirdn의 출력 y(m+1)은 샘플 번호 n = m + kLo*sps - Half에 해당한다.
            y = upfirdn(obj.Symbols(1:kHi - kLo + 1), obj.Taps, sps);
            first = n0 - kLo * sps + obj.Half + 1;
            b = y(first:first + n - 1);
            obj.NextSample = nLast + 1;
        end

        function skip(obj, n)
            % n개를 만들지 않고 건너뛴다(UDP 모드의 건너뜀, 작업 261205 sg-udp 구현 질문 Q3 A). 건너뛴 구간에만 닿는
            % 심볼도 차례대로 뽑아 버리므로, 그 뒤 generate()는 건너뛰지 않고 만들었을 때와 같은 값을 낸다(심볼 k는 늘
            % 같은 데이터). 뽑기만 하는 양이 커도 메모리가 늘지 않게 나눠 뽑는다.
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            if n == 0
                return
            end
            next = obj.NextSample + n;
            kLo = max(obj.FirstSymbol, ceil((next - obj.Half) / obj.Sps));    % 다음 generate()가 쓰는 첫 심볼
            have = obj.BufferStart + numel(obj.Symbols) - 1;
            if kLo - 1 > have
                left = kLo - 1 - have;
                while left > 0
                    count = min(left, 2^20);
                    randi(obj.Stream, numel(obj.Points), count, 1);
                    left = left - count;
                end
                obj.Symbols = complex(zeros(0, 1));
                obj.BufferStart = kLo;
            elseif kLo > obj.BufferStart
                obj.Symbols(1:kLo - obj.BufferStart) = [];
                obj.BufferStart = kLo;
            end
            obj.NextSample = next;
        end
    end
end
