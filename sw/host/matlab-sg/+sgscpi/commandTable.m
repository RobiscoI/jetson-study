function table = commandTable()
% commandTable  SG 원격 명령(SCPI 형태)의 명령 목록. docs/interface.md의 "SG 원격 명령" 표와 같은 내용이다.
%
%   t = sgscpi.commandTable();   구조체 배열(명령 하나에 하나)
%
% 필드
%   Header   문서에 쓰는 머리(예: "[SOURce:]FREQuency[:CW]"). 대문자 부분이 짧은 꼴, 전체가 긴 꼴, [ ]는 생략할 수 있는 마디
%   Nodes    Header를 마디로 나눈 구조체 배열(Short, Long, Optional)
%   Setting  바꾸는 SgSettings 속성 이름. SYSTem:ERRor처럼 설정이 아닌 명령은 ""
%   Kind     값 종류: "bool" | "choice" | "number" | "error"(오류 대기열 질의, 질의만)
%   Choices  Kind가 "choice"이면 [SgSettings 값; 짧은 꼴; 긴 꼴](3 x n string). 답은 짧은 꼴
%   Suffixes 받는 단위와 10의 지수(구조체 배열 Name, Exponent). 비어 있으면 단위를 받지 않는다
%   Format   질의의 답 형식(sprintf). "bool"은 1/0, "choice"는 짧은 꼴
%   QueryOnly 질의만 있는 명령이면 true
%
% 이름은 R&S·Keysight 신호 발생기에서 흔한 마디를 빌렸다(sg-scpi 설계 Q3 A). 같은 명령이 실제 계측기에서
% 그대로 통하지는 않는다. 설계: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md

hz = suffixes(["HZ", "KHZ", "MHZ", "GHZ"], [0, 3, 6, 9]);
noSuffix = suffixes(strings(1, 0), zeros(1, 0));
waveforms = [SgSettings.Waveforms; "CW", "DM", "AM", "FM", "NOIS"; "CW", "DM", "AM", "FM", "NOISE"];
modulations = [SgSettings.Modulations; "BPSK", "QPSK", "PSK8", "QAM16", "QAM64"; ...
    "BPSK", "QPSK", "PSK8", "QAM16", "QAM64"];

table = [ ...
    entry("OUTPut[:STATe]", "RfOn", "bool", noSuffix, "")
    entry("[SOURce:]FUNCtion[:SHAPe]", "Waveform", "choice", noSuffix, "", waveforms)
    entry("[SOURce:]FREQuency[:CW]", "RfHz", "number", hz, "%.0f")
    entry("[SOURce:]POWer[:LEVel][:IMMediate][:AMPLitude]", "LevelDbfs", "number", noSuffix, "%.1f")
    entry("[SOURce:]DM:FORMat", "Modulation", "choice", noSuffix, "", modulations)
    entry("[SOURce:]DM:SRATe", "SymbolRate", "number", hz(1:3), "%.0f")
    entry("[SOURce:]DM:FILTer:ALPHa", "Rolloff", "number", noSuffix, "%.2f")
    entry("[SOURce:]AM[:DEPTh]", "AmDepthPercent", "number", suffixes("PCT", 0), "%.0f")
    entry("[SOURce:]AM:INTernal:FREQuency", "ModFreqHz", "number", hz(1:2), "%.0f")
    entry("[SOURce:]FM:INTernal:FREQuency", "ModFreqHz", "number", hz(1:2), "%.0f")
    entry("[SOURce:]FM[:DEViation]", "FmDeviationHz", "number", hz(1:2), "%.0f")
    entry("[SOURce:]AWGN:STATe", "NoiseOn", "bool", noSuffix, "")
    entry("[SOURce:]AWGN:SNRatio", "SnrDb", "number", suffixes("DB", 0), "%.1f")
    entry("SYSTem:ERRor[:NEXT]", "", "error", noSuffix, "")];
table(end).QueryOnly = true;
end

function e = entry(header, setting, kind, suffixList, format, choices)
if nargin < 6
    choices = strings(3, 0);
end
e = struct("Header", string(header), "Nodes", parseHeader(header), "Setting", string(setting), ...
    "Kind", string(kind), "Choices", choices, "Suffixes", suffixList, "Format", string(format), "QueryOnly", false);
end

function s = suffixes(names, exponents)
s = struct("Name", num2cell(string(names)), "Exponent", num2cell(exponents));
s = reshape(s, 1, []);
end

function nodes = parseHeader(header)
% "[SOURce:]FREQuency[:CW]" -> 마디 3개. 대문자 부분이 짧은 꼴이다.
tokens = regexp(char(header), '(\[:?\w+:?\])|(\w+)', 'match');
nodes = struct("Short", {}, "Long", {}, "Optional", {});
for k = 1:numel(tokens)
    token = tokens{k};
    optional = startsWith(token, "[");
    name = regexprep(token, '[\[\]:]', '');
    short = name(isstrprop(name, 'upper') | isstrprop(name, 'digit'));
    nodes(end + 1) = struct("Short", string(short), "Long", string(upper(name)), "Optional", optional); %#ok<AGROW>
end
end
