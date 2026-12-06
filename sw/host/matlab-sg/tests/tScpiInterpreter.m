classdef tScpiInterpreter < matlab.unittest.TestCase
    % sgscpi.Interpreter(원격 명령 해석기) 시험. 소켓 없이 한 줄씩 실행해 답, SgSettings, 오류 대기열을 본다
    % (sg-scpi 설계 3.3 "단위 시험: 해석기"). 기대 값은 구현이 아니라 설계의 명령 목록과 오류 표에서 적었다.
    % PC, MATLAB, 입력은 합성(명령 글자).

    properties (TestParameter)
        % 설정 명령 13개: 넣을 값(최소, 최대, 중간. 불 값과 고르는 값은 모두)과 질의의 답, SgSettings의 값
        SettingCase = struct( ...
            "OUTP", struct("Command", "OUTP", "Name", "RfOn", "Inputs", ["ON", "OFF", "1", "0"], ...
                "Answers", ["1", "0", "1", "0"], "Values", [true, false, true, false]), ...
            "FUNC", struct("Command", "FUNC", "Name", "Waveform", "Inputs", ["DM", "NOISE", "AM", "FM", "NOIS", "CW"], ...
                "Answers", ["DM", "NOIS", "AM", "FM", "NOIS", "CW"], "Values", ["digital", "noise", "am", "fm", "noise", "cw"]), ...
            "FREQ", struct("Command", "FREQ", "Name", "RfHz", "Inputs", ["70000000", "6000000000", "915100001"], ...
                "Answers", ["70000000", "6000000000", "915100001"], "Values", [70e6, 6e9, 915100001]), ...
            "POW", struct("Command", "POW", "Name", "LevelDbfs", "Inputs", ["-90", "0", "-10.5"], ...
                "Answers", ["-90.0", "0.0", "-10.5"], "Values", [-90, 0, -10.5]), ...
            "DM_FORM", struct("Command", "DM:FORM", "Name", "Modulation", "Inputs", ["BPSK", "QAM64", "PSK8", "QAM16", "QPSK"], ...
                "Answers", ["BPSK", "QAM64", "PSK8", "QAM16", "QPSK"], "Values", ["bpsk", "64qam", "8psk", "16qam", "qpsk"]), ...
            "DM_SRAT", struct("Command", "DM:SRAT", "Name", "SymbolRate", "Inputs", ["1000", "1000000", "250000"], ...
                "Answers", ["1000", "1000000", "250000"], "Values", [1e3, 1e6, 25e4]), ...
            "DM_FILT_ALPH", struct("Command", "DM:FILT:ALPH", "Name", "Rolloff", "Inputs", ["0.1", "1", "0.25"], ...
                "Answers", ["0.10", "1.00", "0.25"], "Values", [0.1, 1, 0.25]), ...
            "AM", struct("Command", "AM", "Name", "AmDepthPercent", "Inputs", ["0", "100", "30"], ...
                "Answers", ["0", "100", "30"], "Values", [0, 100, 30]), ...
            "AM_INT_FREQ", struct("Command", "AM:INT:FREQ", "Name", "ModFreqHz", "Inputs", ["1", "100000", "2500"], ...
                "Answers", ["1", "100000", "2500"], "Values", [1, 1e5, 2500]), ...
            "FM_INT_FREQ", struct("Command", "FM:INT:FREQ", "Name", "ModFreqHz", "Inputs", ["1", "100000", "700"], ...
                "Answers", ["1", "100000", "700"], "Values", [1, 1e5, 700]), ...
            "FM", struct("Command", "FM", "Name", "FmDeviationHz", "Inputs", ["1", "100000", "5000"], ...
                "Answers", ["1", "100000", "5000"], "Values", [1, 1e5, 5000]), ...
            "AWGN_STAT", struct("Command", "AWGN:STAT", "Name", "NoiseOn", "Inputs", ["ON", "OFF", "1", "0"], ...
                "Answers", ["1", "0", "1", "0"], "Values", [true, false, true, false]), ...
            "AWGN_SNR", struct("Command", "AWGN:SNR", "Name", "SnrDb", "Inputs", ["-20", "60", "12.5"], ...
                "Answers", ["-20.0", "60.0", "12.5"], "Values", [-20, 60, 12.5]))
        % 오류 표의 번호마다 입력(그 줄로는 설정이 바뀌지 않는 것)
        ErrorCase = struct( ...
            "e101", struct("Code", -101, "Lines", ["FREQ" + char(255) + " 1e9", "FREQ 1e9" + char(7), "POW -20" + char(13)]), ...
            "e102", struct("Code", -102, "Lines", ["FREQ::CW 1e9", "FREQ?:CW", ";", "FREQ: 1e9", ":", "1FREQ 1e9"]), ...
            "e104", struct("Code", -104, "Lines", ["FREQ ABC", "FREQ MAX", "FREQ ""915""", "FREQ #H10", "FREQ 1.2.3", ...
                "FUNC 1", "DM:FORM 8PSK", "OUTP 'ON'", "POW 1 2"]), ...
            "e108", struct("Code", -108, "Lines", ["FREQ 1e9,2e9", "FREQ? 1", "*IDN? 1", "*RST 1", "*CLS 1"]), ...
            "e109", struct("Code", -109, "Lines", ["FREQ", "OUTP", "FUNC", "DM:FORM", "AWGN:SNR"]), ...
            "e113", struct("Code", -113, "Lines", ["FREQU 1e9", "SOURC:FREQ 1e9", "SOUR1:FREQ 1e9", "FREQ1 1e9", "BAD", ...
                "*IDN", "*RST?", "*OPC", "*XYZ", "SYST:ERR", "OUTP:FREQ 1e9", "SOUR:OUTP ON", "FREQ:CW:CW 1e9"]), ...
            "e131", struct("Code", -131, "Lines", ["FREQ 1 DBM", "DM:SRAT 1 GHZ", "AM 50 HZ", "FM 5 MHZ", "AWGN:SNR 20 DBM"]), ...
            "e138", struct("Code", -138, "Lines", ["POW -10 DBM", "OUTP 1 HZ", "DM:FILT:ALPH 0.3 HZ"]), ...
            "e141", struct("Code", -141, "Lines", ["FUNC SQU", "DM:FORM QAM256", "OUTP YES", "AWGN:STAT MAYBE", "FUNC DIGITAL"]), ...
            "e222", struct("Code", -222, "Lines", ["FREQ 1e12", "FREQ 69999999", "FREQ 915.0000005 MHZ", "POW 0.1", ...
                "POW -90.1", "DM:SRAT 999", "DM:SRAT 1000.5", "DM:FILT:ALPH 1.01", "AM 101", "AM:INT:FREQ 0", ...
                "FM:INT:FREQ 100001", "FM 100001", "AWGN:SNR 60.1", "POW 1e400"]), ...
            "e224", struct("Code", -224, "Lines", ["OUTP 2", "OUTP 0.5", "AWGN:STAT -1"]))
    end

    properties
        Settings
        Interp
        Notes = strings(0, 1)
    end

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
        end
    end

    methods (TestMethodSetup)
        function makeInterpreter(tc)
            tc.Settings = SgSettings();
            tc.Interp = sgscpi.Interpreter(tc.Settings);
            tc.Interp.Verbose = false;
            tc.Notes = strings(0, 1);
            tc.Interp.NoteFcn = @(text) tc.keepNote(text);
        end
    end

    methods (Test)
        %% 설정 뒤 질의 (FR-14)
        function settingThenQuery(tc, SettingCase)
            p = SettingCase;
            for k = 1:numel(p.Inputs)
                tc.verifyEqual(tc.Interp.execute(p.Command + " " + p.Inputs(k)), "", "설정 명령에는 답하지 않음");
                tc.verifyEqual(tc.Interp.execute(p.Command + "?"), p.Answers(k), p.Command + " " + p.Inputs(k));
                tc.verifyEqual(tc.Settings.(p.Name), p.Values(k), p.Command + " " + p.Inputs(k));
            end
            tc.verifyEmpty(tc.Interp.ErrorQueue);
            tc.verifyEmpty(tc.Notes, "성공한 명령은 알리지 않음");
        end

        function amAndFmShareModulationFrequency(tc)
            tc.Interp.execute("AM:INT:FREQ 2500");
            tc.verifyEqual(tc.Interp.execute("FM:INT:FREQ?"), "2500");
            tc.Interp.execute("FM:INT:FREQ 700");
            tc.verifyEqual(tc.Interp.execute("AM:INT:FREQ?"), "700");
            tc.verifyEqual(tc.Settings.ModFreqHz, 700);
        end

        %% 이름 규칙
        function headerForms(tc)
            % 짧은 꼴, 긴 꼴, 대소문자, 생략할 수 있는 마디, 머리 앞의 :
            forms = ["FREQ", "FREQUENCY", "freq", "Frequency", ":FREQ", "SOUR:FREQ", "SOURCE:FREQUENCY:CW", ...
                ":source:freq:cw", "FREQ:CW", "sour:frequency"];
            for k = 1:numel(forms)
                hz = 1e9 + k;
                tc.verifyEqual(tc.Interp.execute(sprintf("%s %d", forms(k), hz)), "", forms(k));
                tc.verifyEqual(tc.Settings.RfHz, hz, forms(k));
                tc.verifyEqual(tc.Interp.execute(forms(k) + "?"), string(sprintf("%d", hz)), forms(k) + "?");
            end
            pairs = [ ...
                "POW -20", "POW?", "-20.0"; "SOUR:POW:LEV:IMM:AMPL -21", "POWER:LEVEL:IMMEDIATE:AMPLITUDE?", "-21.0"; ...
                "POWER:AMPLITUDE -22", "POW:LEV?", "-22.0"; "OUTP:STAT ON", "OUTPUT:STATE?", "1"; ...
                "output off", "outp?", "0"; "FUNC:SHAP AM", "SOUR:FUNCTION:SHAPE?", "AM"; ...
                "AM:DEPT 40", "SOURCE:AM:DEPTH?", "40"; "FM:DEV 3000", "FM:DEVIATION?", "3000"; ...
                "DM:FORMAT QAM16", "dm:form?", "QAM16"; "DM:SRATE 2000", "DM:SRAT?", "2000"; ...
                "DM:FILTER:ALPHA 0.5", "SOUR:DM:FILT:ALPH?", "0.50"; "AM:INTERNAL:FREQUENCY 1234", "FM:INT:FREQ?", "1234"; ...
                "AWGN:STATE 1", "AWGN:STAT?", "1"; "AWGN:SNRATIO 3", "SOUR:AWGN:SNR?", "3.0"];
            for k = 1:size(pairs, 1)
                tc.verifyEqual(tc.Interp.execute(pairs(k, 1)), "", pairs(k, 1));
                tc.verifyEqual(tc.Interp.execute(pairs(k, 2)), pairs(k, 3), pairs(k, 1) + " -> " + pairs(k, 2));
            end
            tc.verifyEqual(tc.Interp.execute("BAD"), "");
            tc.verifyEqual(tc.Interp.execute("SYSTEM:ERROR:NEXT?"), "-113,""Undefined header;BAD""", "SYST:ERR의 긴 꼴");
            tc.verifyEmpty(tc.Interp.ErrorQueue);
        end

        function whitespaceAndTabs(tc)
            tc.verifyEqual(tc.Interp.execute("  :FREQ   1E9  ;  FREQ?  "), "1000000000");
            tc.verifyEqual(tc.Interp.execute("FREQ" + char(9) + "915.2" + char(9) + "MHZ;" + char(9) + "FREQ?"), "915200000", "탭");
            tc.verifyEqual(tc.Interp.execute(""), "", "빈 줄은 무시");
            tc.verifyEqual(tc.Interp.execute("   " + char(9)), "", "공백만 있는 줄은 무시");
            tc.verifyEmpty(tc.Interp.ErrorQueue);
        end

        %% 단위
        function suffixes(tc)
            cases = [ ...
                "FREQ 915.1 MHZ", "FREQ?", "915100000"; "FREQ 915.1MHZ", "FREQ?", "915100000"; ...
                "FREQ 2.4 GHZ", "FREQ?", "2400000000"; "FREQ 4129.906722 MHZ", "FREQ?", "4129906722"; ...
                "FREQ 70000 KHZ", "FREQ?", "70000000"; "FREQ 1e9 HZ", "FREQ?", "1000000000"; ...
                "freq 915.3 mhz", "FREQ?", "915300000"; "FREQ 0.07 GHZ", "FREQ?", "70000000"; ...
                "FREQ 100E-3 GHZ", "FREQ?", "100000000"; "DM:SRAT 100 KHZ", "DM:SRAT?", "100000"; ...
                "DM:SRAT 1 MHZ", "DM:SRAT?", "1000000"; "AM 50 PCT", "AM?", "50"; ...
                "AM:INT:FREQ 1.5 KHZ", "AM:INT:FREQ?", "1500"; "FM 5 KHZ", "FM?", "5000"; ...
                "AWGN:SNR 20 DB", "AWGN:SNR?", "20.0"];
            for k = 1:size(cases, 1)
                tc.verifyEqual(tc.Interp.execute(cases(k, 1) + ";" + cases(k, 2)), cases(k, 3), cases(k, 1));
            end
            tc.verifyEqual(tc.Interp.execute("FREQ 70000 KHZ"), "");      % 70 MHz는 받지만
            tc.verifyEqual(tc.Settings.RfHz, 70e6);
            tc.verifyEqual(tc.errorCodeOf("FREQ 1 DBM"), -131);
            tc.verifyEqual(tc.errorCodeOf("POW -10 DBM"), -138);
            tc.verifyEqual(tc.Settings.RfHz, 70e6, "오류 뒤 설정은 그대로");
        end

        function suffixExponentIsExact(tc)
            % 단위의 배수를 지수 글자로 더한다(설계 3.1). 곱하면 1 Hz 단위 입력의 일부가 정수가 아니게 된다
            % (PC Python 확인: MHz 소수 6자리 20만 개 중 6,231개). MATLAB에서도 지수 방식이 모두 정확한지 본다.
            tc.assertNotEqual(str2double("4129.906722") * 1e6, 4129906722, "곱하면 정수가 아니게 되는 예(시험의 뜻)");
            rng(5025, "twister");
            units = ["KHZ", "MHZ", "GHZ"];
            digits = [3, 6, 9];
            lows = [70e3, 70, 0.07];
            for u = 1:3
                scale = 10^digits(u);
                whole = randi([ceil(lows(u)), floor(6e9 / 10^(3 * u))], 1, 700);
                frac = randi([0, scale - 1], 1, 700);
                product = 0;
                for k = 1:numel(whole)
                    text = sprintf("%d.%0*d", whole(k), digits(u), frac(k));
                    want = whole(k) * scale + frac(k);              % 정수 연산(2^53보다 작음)
                    if want < 70e6 || want > 6e9
                        continue
                    end
                    product = product + (str2double(text) * scale ~= want);
                    got = tc.Interp.execute("FREQ " + text + " " + units(u) + ";FREQ?");
                    tc.verifyEqual(got, string(sprintf("%d", want)), text + " " + units(u));
                end
                tc.log(1, sprintf("%s 700개 중 곱하면 정수가 아니게 되는 입력 %d개", units(u), product));
            end
            tc.verifyEmpty(tc.Interp.ErrorQueue);
        end

        %% 반올림과 -0
        function roundingAndNegativeZero(tc)
            cases = ["POW -10.04", "POW?", "-10.0"; "POW -0.04", "POW?", "0.0"; "DM:FILT:ALPH 0.354", "DM:FILT:ALPH?", "0.35"; ...
                "AM 50.4", "AM?", "50"; "AWGN:SNR 12.34", "AWGN:SNR?", "12.3"; "AWGN:SNR -0.04", "AWGN:SNR?", "0.0"; ...
                "POW -0", "POW?", "0.0"];
            for k = 1:size(cases, 1)
                tc.verifyEqual(tc.Interp.execute(cases(k, 1) + ";" + cases(k, 2)), cases(k, 3), cases(k, 1));
            end
            tc.verifyEmpty(tc.Interp.ErrorQueue);
        end

        %% 오류 번호
        function errorCodes(tc, ErrorCase)
            for line = ErrorCase.Lines
                before = tc.Settings.snapshot();
                tc.verifyEqual(tc.Interp.execute(line), "", "답하지 않음: " + line);
                tc.verifyEqual(tc.Settings.snapshot(), before, "설정은 그대로: " + line);
                reply = tc.Interp.execute("SYST:ERR?");
                tc.verifyTrue(startsWith(reply, sprintf('%d,"', ErrorCase.Code)), line + " -> " + reply);
                tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "0,""No error""", "오류 하나만: " + line);
            end
            tc.verifyEqual(numel(tc.Notes), numel(ErrorCase.Lines), "오류마다 알림 하나");
            tc.verifyTrue(all(startsWith(tc.Notes, sprintf("원격 명령 오류 %d: ", ErrorCase.Code))));
        end

        function errorDescriptions(tc)
            % 설명은 "<표준 글>;<받은 명령, 40자까지>(: 자세한 내용)". -222는 범위, 알림에는 SgSettings의 이유.
            tc.Interp.execute("FREQ 1e12");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), ...
                "-222,""Data out of range;FREQ 1e12: 70000000 to 6000000000 Hz, integer""");
            tc.Interp.execute("POW 5");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-222,""Data out of range;POW 5: -90 to 0 dBFS, step 0.1""");
            tc.Interp.execute("DM:FILT:ALPH 2");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-222,""Data out of range;DM:FILT:ALPH 2: 0.1 to 1, step 0.01""");
            reference = SgSettings();
            try
                reference.RfHz = 1e12;
            catch err
            end
            tc.verifyEqual(tc.Notes(1), "원격 명령 오류 -222: " + string(err.message), "알림에는 SgSettings의 한국어 이유");
            tc.Interp.execute("FUNC SQU");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-141,""Invalid character data;FUNC SQU: CW, DM, AM, FM, NOIS""");
            tc.Interp.execute("FREQ ""1""");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), ...
                "-104,""Data type error;FREQ '1': string, block or non-decimal data not accepted""", """는 '로");
            tc.Interp.execute("BADHEADER" + strjoin(repmat("A", 1, 50), "") + " 1");
            reply = tc.Interp.execute("SYST:ERR?");
            tc.verifyEqual(reply, "-113,""Undefined header;BADHEADER" + strjoin(repmat("A", 1, 28), "") + "...""", ...
                "받은 명령은 40자까지");
            tc.Interp.addError(-363, strjoin(repmat("x", 1, 400), ""));
            reply = tc.Interp.execute("SYST:ERR?");
            tc.verifyEqual(strlength(reply), strlength("-363,""""") + 255, "설명은 255자까지");
            tc.Interp.execute("FREQ" + char(255) + " 1");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-101,""Invalid character;FREQ? 1: code 0xFF at column 5""");
        end

        function unexpectedErrorIsMinus200(tc)
            % SgSettings:range가 아닌 오류(여기서는 지운 SgSettings)는 -200이고, 그 줄의 나머지는 실행하지 않는다.
            delete(tc.Settings);
            tc.verifyEqual(tc.Interp.execute("*IDN?;FREQ 1e9;*OPC?"), "jetson-study,MATLAB SG,0,1.0");
            tc.verifyEqual(tc.Interp.execute("FREQ?"), "");
            q = [tc.Interp.execute("SYST:ERR?"), tc.Interp.execute("SYST:ERR?"), tc.Interp.execute("SYST:ERR?")];
            tc.verifyTrue(startsWith(q(1), "-200,""Execution error;FREQ 1e9: "), q(1));
            tc.verifyTrue(startsWith(q(2), "-200,""Execution error;FREQ?: "), q(2));
            tc.verifyEqual(q(3), "0,""No error""");
            tc.verifyTrue(all(startsWith(tc.Notes, "원격 명령 오류 -200: 예상하지 못한 오류: ")));
        end

        %% 대기열
        function queueOverflow(tc)
            for k = 1:11
                tc.Interp.execute("BAD" + k);
            end
            tc.verifyEqual(numel(tc.Interp.ErrorQueue), 10);
            for k = 1:9
                tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), string(sprintf('-113,"Undefined header;BAD%d"', k)));
            end
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-350,""Queue overflow""", "10번째는 -350");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "0,""No error""");
            for k = 1:3
                tc.Interp.execute("BAD");
            end
            tc.Interp.execute("*CLS");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "0,""No error""", "*CLS가 비움");
            tc.Interp.execute("BAD");
            tc.Interp.clearErrors();
            tc.verifyEmpty(tc.Interp.ErrorQueue, "clearErrors(새 연결)가 비움");
        end

        %% 여러 명령
        function severalCommandsOnOneLine(tc)
            tc.verifyEqual(tc.Interp.execute("FREQ 1e9;POW -20"), "");
            tc.verifyEqual([tc.Settings.RfHz, tc.Settings.LevelDbfs], [1e9, -20], "둘 다 적용");
            tc.verifyEqual(tc.Interp.execute("FREQ?;POW?"), "1000000000;-20.0");
            tc.verifyEqual(tc.Interp.execute("FREQ 1e12;OUTP ON"), "");
            tc.verifyFalse(tc.Settings.RfOn, "오류 뒤의 명령은 실행하지 않음");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-222,""Data out of range;FREQ 1e12: 70000000 to 6000000000 Hz, integer""");
            tc.verifyEqual(tc.Interp.execute("FREQ?;BAD;POW?"), "1000000000", "오류 앞 질의의 답만");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?;SYST:ERR?"), "-113,""Undefined header;BAD"";0,""No error""");
            tc.verifyEqual(tc.Interp.execute("FREQ 2e9;"), "", "끝의 ;도 빈 명령");
            tc.verifyEqual(tc.Settings.RfHz, 2e9, "빈 명령 앞은 실행됨");
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-102,""Syntax error;empty command""");
        end

        %% 공통 명령
        function commonCommands(tc)
            idn = tc.Interp.execute("*IDN?");
            tc.verifyEqual(idn, "jetson-study,MATLAB SG,0,1.0");
            tc.verifyEqual(numel(split(idn, ",")), 4, "네 칸");
            tc.verifyEqual(tc.Interp.execute("*idn?"), idn, "소문자");
            tc.verifyEqual(tc.Interp.execute("*OPC?"), "1");
            tc.verifyEqual(tc.Interp.execute("*WAI"), "");
            tc.verifyEmpty(tc.Interp.ErrorQueue);

            commands = ["OUTP ON", "FUNC FM", "FREQ 2e9", "POW -30", "DM:FORM BPSK", "DM:SRAT 5000", "DM:FILT:ALPH 0.5", ...
                "AM 10", "AM:INT:FREQ 50", "FM 100", "AWGN:STAT ON", "AWGN:SNR 3"];
            tc.verifyEqual(tc.Interp.execute(strjoin(commands, ";")), "");
            tc.Interp.execute("BAD");
            tc.verifyEqual(tc.Interp.execute("*RST"), "");
            % 기본값: SgSettings를 새로 만들 때의 값(RF 꺼짐). 설계의 명령 목록 순서
            queries = ["OUTP?", "FUNC?", "FREQ?", "POW?", "DM:FORM?", "DM:SRAT?", "DM:FILT:ALPH?", "AM?", ...
                "AM:INT:FREQ?", "FM:INT:FREQ?", "FM?", "AWGN:STAT?", "AWGN:SNR?"];
            defaults = ["0", "CW", "915100000", "-10.0", "QPSK", "100000", "0.35", "50", "1000", "1000", "5000", "0", "20.0"];
            tc.verifyEqual(tc.Interp.execute(strjoin(queries, ";")), strjoin(defaults, ";"));
            tc.verifyEqual(tc.Settings.snapshot(), SgSettings().snapshot());
            tc.verifyEqual(tc.Interp.execute("SYST:ERR?"), "-113,""Undefined header;BAD""", "*RST는 오류 대기열을 그대로 둠");
        end

        %% 답의 글자
        function repliesAreAscii(tc)
            lines = ["*IDN?", "FREQ?;POW?;FUNC?;DM:FORM?;DM:SRAT?;DM:FILT:ALPH?;AM?;FM?;AWGN:SNR?;OUTP?;AWGN:STAT?", ...
                "FREQ 1e12", "POW 5", "FUNC SQU", "FREQ" + char(200) + "?", "FREQ """ + char(181) + """", ...
                "BAD" + char(9) + "X", "*RST 1", "FREQ 1 DBM", "SOUR1:FREQ 1", "OUTP 2"];
            replies = strings(1, 0);
            for line = lines
                replies(end + 1) = tc.Interp.execute(line); %#ok<AGROW>
            end
            for k = 1:12
                replies(end + 1) = tc.Interp.execute("SYST:ERR?"); %#ok<AGROW>
            end
            text = char(strjoin(replies, ""));
            tc.verifyTrue(all(text >= 32 & text <= 126), "모든 답이 0x20–0x7E");
            tc.verifyEqual(replies(end), "0,""No error""");
        end

        function countsAreKept(tc)
            tc.Interp.execute("FREQ 1e9;FREQ?;POW?");
            tc.Interp.execute("BAD;FREQ 1e9");
            tc.Interp.execute("");
            c = tc.Interp.Counts;
            tc.verifyEqual([c.commands, c.queries, c.errors], [4, 2, 1], "오류 뒤 실행하지 않은 명령은 세지 않음");
        end
    end

    methods (Access = private)
        function keepNote(tc, text)
            tc.Notes(end + 1, 1) = text;
        end

        function code = errorCodeOf(tc, line)
            % 한 줄을 실행하고 대기열의 가장 오래된 오류 번호(없으면 0)를 꺼낸다.
            tc.Interp.execute(line);
            reply = tc.Interp.execute("SYST:ERR?");
            code = sscanf(reply, "%d", 1);
        end
    end
end
