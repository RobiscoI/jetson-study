classdef CwToneSource < handle
    % CwToneSource  블록 사이가 끊기지 않는 CW 톤을 int16 I/Q로 만든다.
    %
    %   src = CwToneSource(rfHz, levelDbfs)
    %   src.reset(fcHz, fsHz)      수신 설정을 받아 샘플 번호를 0으로 되돌린다
    %   iq = src.step(n)           다음 n개. int16, n x 2 (I, Q)
    %   src.skip(n)                n개를 만들지 않고 샘플 번호만 옮긴다(UDP 모드의 건너뜀)
    %
    % 톤은 기저대역에서 RfHz - fcHz에 놓인다. 이 값이 -fs/2 이상 fs/2 미만이 아니면 0을 낸다.
    % 0 dBFS는 진폭 32767이다. RfOn이 false이면 0을 낸다(전송은 이어진다).
    %
    % 위상은 누적하지 않고 샘플 번호에서 계산한다. 주파수와 샘플 번호가 정수이므로
    % mod(f*n, fs)를 오차 없이 구할 수 있고, 블록을 어떻게 나눠도 결과가 같다.
    % 실행 중에 RfHz를 바꾸면 그 지점에서 위상이 이어지지 않는다(신호 생성 단위에서 다룬다).

    properties (Constant)
        FullScale = 32767
    end

    properties
        RfHz (1,1) double {mustBeInteger, mustBeNonnegative} = 915100000
        LevelDbfs (1,1) double {mustBeLessThanOrEqual(LevelDbfs, 0)} = -10
        RfOn (1,1) logical = true
    end

    properties (SetAccess = private)
        FcHz (1,1) double = 915000000
        FsHz (1,1) double = 1000000
        NextSample (1,1) double = 0     % 다음에 만들 샘플의 번호(START부터 센다)
    end

    methods
        function obj = CwToneSource(rfHz, levelDbfs)
            if nargin >= 1
                obj.RfHz = rfHz;
            end
            if nargin >= 2
                obj.LevelDbfs = levelDbfs;
            end
        end

        function reset(obj, fcHz, fsHz, firstSample)
            % 수신 설정을 바꾸고 샘플 번호를 되돌린다. firstSample은 시험용(기본 0).
            arguments
                obj
                fcHz (1,1) double {mustBeInteger, mustBeNonnegative}
                fsHz (1,1) double {mustBeInteger, mustBePositive}
                firstSample (1,1) double {mustBeInteger, mustBeNonnegative} = 0
            end
            obj.FcHz = fcHz;
            obj.FsHz = fsHz;
            obj.NextSample = firstSample;
        end

        function tf = inBand(obj)
            % 톤이 수신 대역 안에 있는가.
            offset = obj.RfHz - obj.FcHz;
            tf = offset >= -obj.FsHz / 2 && offset < obj.FsHz / 2;
        end

        function iq = step(obj, n)
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            if ~obj.RfOn || ~obj.inBand()
                iq = zeros(n, 2, 'int16');
            else
                offset = obj.RfHz - obj.FcHz;
                index = obj.NextSample + (0:n-1).';
                % f*n을 fs로 나눈 나머지. n을 먼저 fs로 나눠 곱이 2^53을 넘지 않게 한다.
                turns = mod(offset * mod(index, obj.FsHz), obj.FsHz) / obj.FsHz;
                amplitude = obj.FullScale * 10^(obj.LevelDbfs / 20);
                value = round(amplitude * [cos(2 * pi * turns), sin(2 * pi * turns)]);
                iq = int16(max(min(value, obj.FullScale), -obj.FullScale));
            end
            obj.NextSample = obj.NextSample + n;
        end

        function skip(obj, n)
            % n개를 만들지 않고 샘플 번호만 옮긴다(가상 보드의 UDP 모드 건너뜀, 작업 261205 sg-udp 구현 질문 Q3 A).
            % 위상은 샘플 번호에서 계산하므로 그 뒤 step()은 건너뛰지 않았을 때와 같은 값을 낸다.
            arguments
                obj
                n (1,1) double {mustBeInteger, mustBeNonnegative}
            end
            obj.NextSample = obj.NextSample + n;
        end
    end
end
