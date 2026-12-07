classdef tSgMainArgs < matlab.unittest.TestCase
    % sgapp.mainArgs(SG 실행 파일의 인수 읽기) 시험. sg-exe 설계 3.3 "단위 시험"의 M1–M5.
    % 화면도 소켓도 쓰지 않는다. 기대값은 설계 3.1 "동작"의 인수 표를 보고 적었다.

    properties (TestParameter)
        % M4: 잘못된 인수와 메시지에 들어 있어야 할 글자
        BadCase = struct( ...
            "unknownOption", struct("Args", ["--bind" "127.0.0.1" "--verbose"], "Has", "--verbose"), ...
            "singleDash", struct("Args", "-p", "Has", "-p"), ...
            "udpNotAnArgument", struct("Args", "--udp", "Has", "--udp"), ...
            "missingValueAtEnd", struct("Args", "--port", "Has", "--port"), ...
            "missingValueBeforeOption", struct("Args", ["--bind" "--port" "5100"], "Has", "--bind"), ...
            "portNotNumber", struct("Args", ["--port" "abc"], "Has", "abc"), ...
            "portFraction", struct("Args", ["--port" "5100.5"], "Has", "5100.5"), ...
            "portNegative", struct("Args", ["--port" "-1"], "Has", "-1"), ...
            "portZero", struct("Args", ["--port" "0"], "Has", "1–65535"), ...
            "portTooLarge", struct("Args", ["--port" "65536"], "Has", "65536"), ...
            "scpiPortTooLarge", struct("Args", ["--scpi-port" "65536"], "Has", "0–65535"), ...
            "scpiPortNotNumber", struct("Args", ["--scpi-port" "x"], "Has", "x"), ...
            "portTwice", struct("Args", ["--port" "5100" "--port" "5101"], "Has", "--port"), ...
            "notAnAddress", struct("Args", "localhost", "Has", "localhost"), ...
            "bareNumber", struct("Args", "5100", "Has", "5100"), ...
            "emptyArgument", struct("Args", "", "Has", "알 수 없는 인수"))
        % M3: 주소를 두 번 준 꼴
        TwoAddresses = struct( ...
            "positionalThenBind", ["192.168.55.100" "--bind" "127.0.0.1"], ...
            "bindThenPositional", ["--bind" "127.0.0.1" "192.168.55.100"], ...
            "twoPositionals", ["192.168.55.100" "192.168.10.1"], ...
            "bindTwice", ["--bind" "127.0.0.1" "--bind" "127.0.0.2"])
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
        end
    end

    methods (Test)
        function noArguments(tc)
            % M1
            for args = {strings(1, 0), strings(0, 0), string({})}
                parsed = sgapp.mainArgs(args{1});
                tc.verifyEqual(parsed.Options, struct());
                tc.verifyEmpty(fieldnames(parsed.Options));
                tc.verifyFalse(parsed.Help);
            end
            parsed = sgapp.mainArgs();
            tc.verifyEmpty(fieldnames(parsed.Options));
        end

        function eachOption(tc)
            % M2: 준 것만 나온다
            parsed = sgapp.mainArgs(["--bind" "127.0.0.1"]);
            tc.verifyEqual(parsed.Options, struct("BindAddress", "127.0.0.1"));
            parsed = sgapp.mainArgs(["--port" "5100"]);
            tc.verifyEqual(parsed.Options, struct("Port", 5100));
            parsed = sgapp.mainArgs(["--scpi-bind" "192.168.55.100"]);
            tc.verifyEqual(parsed.Options, struct("ScpiAddress", "192.168.55.100"));
            parsed = sgapp.mainArgs(["--scpi-port" "5026"]);
            tc.verifyEqual(parsed.Options, struct("ScpiPort", 5026));
            tc.verifyFalse(parsed.Help);
        end

        function allOptions(tc)
            % M2: 모두. 순서가 달라도 같다. 포트는 숫자(double)
            expected = struct("BindAddress", "127.0.0.1", "Port", 5100, "ScpiAddress", "127.0.0.2", "ScpiPort", 5125);
            parsed = sgapp.mainArgs(["--bind" "127.0.0.1" "--port" "5100" "--scpi-bind" "127.0.0.2" "--scpi-port" "5125"]);
            tc.verifyEqual(parsed.Options, expected);
            tc.verifyClass(parsed.Options.Port, "double");
            tc.verifyClass(parsed.Options.BindAddress, "string");
            parsed = sgapp.mainArgs(["--scpi-port" "5125" "--scpi-bind" "127.0.0.2" "--port" "5100" "--bind" "127.0.0.1"]);
            tc.verifyEqual(orderfields(parsed.Options), orderfields(expected));
        end

        function portLimits(tc)
            % M2, M4: 경계값. --scpi-port 0은 된다(원격 명령을 열지 않음)
            tc.verifyEqual(sgapp.mainArgs(["--port" "1"]).Options.Port, 1);
            tc.verifyEqual(sgapp.mainArgs(["--port" "65535"]).Options.Port, 65535);
            tc.verifyEqual(sgapp.mainArgs(["--scpi-port" "0"]).Options.ScpiPort, 0);
            tc.verifyEqual(sgapp.mainArgs(["--scpi-port" "65535"]).Options.ScpiPort, 65535);
            tc.verifyEqual(sgapp.mainArgs(["--port" "05100"]).Options.Port, 5100);
        end

        function addressOnly(tc)
            % M3: 주소 하나만. 다른 옵션과 섞어도 된다
            parsed = sgapp.mainArgs("192.168.55.100");
            tc.verifyEqual(parsed.Options, struct("BindAddress", "192.168.55.100"));
            parsed = sgapp.mainArgs(["--port" "5100" "127.0.0.1" "--scpi-port" "0"]);
            tc.verifyEqual(orderfields(parsed.Options), ...
                orderfields(struct("BindAddress", "127.0.0.1", "Port", 5100, "ScpiPort", 0)));
        end

        function bindAddressIsPassedAsIs(tc)
            % --bind의 값은 꼴을 보지 않는다(PC에 없는 주소나 이름은 SgApp이 "포트 열기 실패"로 보인다. FR-07)
            tc.verifyEqual(sgapp.mainArgs(["--bind" "localhost"]).Options.BindAddress, "localhost");
            tc.verifyEqual(sgapp.mainArgs(["--bind" "10.255.255.1"]).Options.BindAddress, "10.255.255.1");
        end

        function addressTwice(tc, TwoAddresses)
            % M3: 주소 하나와 --bind를 함께 주면 sgmain:usage
            try
                sgapp.mainArgs(TwoAddresses);
                tc.verifyFail("오류가 나야 한다");
            catch err
                tc.verifyEqual(err.identifier, 'sgmain:usage');
                tc.verifySubstring(err.message, "두 번");
            end
        end

        function badArguments(tc, BadCase)
            % M4: sgmain:usage와 무엇이 잘못됐는지
            try
                sgapp.mainArgs(BadCase.Args);
                tc.verifyFail("오류가 나야 한다");
            catch err
                tc.verifyEqual(err.identifier, 'sgmain:usage');
                tc.verifySubstring(err.message, BadCase.Has);
            end
        end

        function help(tc)
            % M5: --help, -h. 다른 인수가 잘못돼 있어도 사용법을 보인다
            for args = {"--help", "-h", ["--bind" "127.0.0.1" "--help"], ["--nope" "--help"], ["--help" "--port"]}
                parsed = sgapp.mainArgs(args{1});
                tc.verifyTrue(parsed.Help);
                tc.verifyEmpty(fieldnames(parsed.Options));
            end
        end
    end
end
