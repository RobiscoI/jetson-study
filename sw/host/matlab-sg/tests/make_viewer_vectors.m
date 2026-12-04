function files = make_viewer_vectors(outDir)
% make_viewer_vectors  젯슨 표시기(viewer-mod)의 심볼 계산을 시험할 벡터를 만든다.
%
%   make_viewer_vectors()              sw/shared/test-vectors/sg-signals/ 에 쓴다
%   make_viewer_vectors(outDir)        다른 폴더에 쓴다(다시 만들어 같은지 비교할 때)
%   files = make_viewer_vectors(...)   쓴 파일의 경로(string 배열)
%
% 신호원 SignalSource(sg-signals)로 디지털 변조 파형 4개를 만들고, RRC 계수 비교용으로 MATLAB
% rcosdesign의 값을 rrc-taps.json에 적는다. 씨앗이 고정이라 다시 돌리면 같은 파일이 나온다.
% 시험(runtests)이 아니다. 스크립트가 아닌 함수 파일이라 runtests("tests")가 고르지 않는다.
%
% 형식 (자세한 것은 sw/shared/test-vectors/sg-signals/README.md)
%   <이름>.iq16  int16 리틀 엔디언, 샘플마다 I, Q 순서(샘플당 4바이트). 풀스케일 32767.
%                첫 샘플의 번호는 0(START 직후의 first_sample 0과 같다)
%   <이름>.json  설정, 씨앗, 심볼 번호(0..M-1, 심볼 -10부터), 성상점. 실수는 17자리 유효숫자(ASCII)
%   rrc-taps.json  rcosdesign(롤오프, 20, sps, "sqrt") 값. 롤오프 0.1, 0.25, 0.35, 1.0 x sps 2, 4, 8
%
% 만든 뒤 스스로 확인하는 것: 클리핑 없음, 파일 하나 32,000바이트 이하(설계의 32 KB), 기준 수신기
% (rcosdesign과 conv, tSignalSource와 같은 방법)로 되돌린 심볼이 JSON의 심볼 번호와 모두 같음.
% 하나라도 어긋나면 오류를 내고 멈춘다.
arguments
    outDir (1,1) string = ""
end
here = fileparts(mfilename("fullpath"));            % .../sw/host/matlab-sg/tests
sgDir = fileparts(here);                            % .../sw/host/matlab-sg
if outDir == ""
    outDir = fullfile(sgDir, "..", "..", "shared", "test-vectors", "sg-signals");
end
if ~any(strcmp(strsplit(path, pathsep), sgDir))
    addpath(sgDir);
    restore = onCleanup(@() rmpath(sgDir)); %#ok<NASGU>
end
if ~isfolder(outDir)
    mkdir(outDir);
end

fcHz = 915000000;
fsHz = 1000000;
levelDbfs = -10;
seed = 1;
span = DigitalModulator.Span;                       % 20심볼
limitBytes = 32000;
release = string(version("-release"));

% 이름, 변조 방식, sps, 롤오프, 심볼 수. 심볼 수는 파일 하나가 32,000바이트를 넘지 않게 정했다.
vectors = { ...
    "qpsk-sps4-r035",   "qpsk",  4,  0.35, 1024; ...
    "16qam-sps8-r010",  "16qam", 8,  0.10, 1000; ...
    "64qam-sps10-r035", "64qam", 10, 0.35, 800; ...
    "8psk-sps2-r100",   "8psk",  2,  1.00, 1024};

files = strings(0, 1);
for v = 1:size(vectors, 1)
    [name, modulation, sps, rolloff, symbols] = vectors{v, :};
    s = SgSettings();
    s.Waveform = "digital";
    s.Modulation = modulation;
    s.SymbolRate = fsHz / sps;
    s.Rolloff = rolloff;
    s.RfHz = fcHz;                                  % RF = fc: 성상도가 돌지 않는다
    s.LevelDbfs = levelDbfs;
    s.NoiseOn = false;
    s.RfOn = true;
    src = SignalSource(s, Seed = seed);
    src.reset(fcHz, fsHz);
    n = symbols * sps;
    iq = src.step(n);
    if src.Status.ClippedTotal ~= 0 || src.Status.Sps ~= sps || ~src.Status.Active
        error("make_viewer_vectors:source", "%s: 신호원 상태가 예상과 다름 (클리핑 %d, sps %g)", ...
            name, src.Status.ClippedTotal, src.Status.Sps);
    end

    % 심볼 번호: 씨앗 1의 randi 순서. 처음 span/2개는 심볼 -10..-1(DigitalModulator가 미리 뽑는 것).
    % n개를 만드는 데 쓰는 심볼은 -span/2 .. symbols - 1 + span/2 이다.
    points = sgsig.constellation(modulation);
    stream = RandStream("mt19937ar", "Seed", seed);
    index = randi(stream, numel(points), symbols + span, 1) - 1;
    [evm, decided, k] = checkSymbols(iq, sps, rolloff, span, points);
    want = index(k + span / 2 + 1);
    if ~isequal(decided, want)
        error("make_viewer_vectors:symbols", "%s: 기준 수신기로 되돌린 심볼이 씨앗의 심볼과 다름", name);
    end
    if evm > 0.01
        error("make_viewer_vectors:evm", "%s: 기준 수신기의 EVM %.3f %%가 1 %%를 넘음", name, 100 * evm);
    end

    iqFile = fullfile(outDir, name + ".iq16");
    writeBytes(iqFile, typecast(reshape(int16(iq).', [], 1), "uint8"), limitBytes);
    meta = [ ...
        "{"
        "  ""name"": """ + name + ""","
        "  ""iq_file"": """ + name + ".iq16"","
        "  ""format"": ""int16 little-endian, I and Q interleaved per sample (4 bytes per sample)"","
        "  ""full_scale"": 32767,"
        "  ""samples"": " + n + ","
        "  ""first_sample"": 0,"
        "  ""fc_hz"": " + fcHz + ","
        "  ""fs_hz"": " + fsHz + ","
        "  ""rf_hz"": " + fcHz + ","
        "  ""level_dbfs"": " + num(levelDbfs) + ","
        "  ""modulation"": """ + modulation + ""","
        "  ""m"": " + numel(points) + ","
        "  ""symbol_rate"": " + (fsHz / sps) + ","
        "  ""sps"": " + sps + ","
        "  ""rolloff"": " + num(s.Rolloff) + ","
        "  ""rrc_span"": " + span + ","
        "  ""seed"": " + seed + ","
        "  ""noise"": false,"
        "  ""first_symbol"": " + (-span / 2) + ","
        "  ""symbols"": [" + join(compose("%d", index), ",") + "],"
        "  ""points"": [" + join(compose("[%s,%s]", num(real(points)), num(imag(points))), ",") + "],"
        "  ""matlab_release"": """ + release + ""","
        "  ""reference_evm"": " + num(evm)
        "}"];
    jsonFile = fullfile(outDir, name + ".json");
    writeBytes(jsonFile, unicode2native(char(join(meta, newline) + newline), "UTF-8"), limitBytes);
    files = [files; iqFile; jsonFile]; %#ok<AGROW>
    fprintf("%s: %s, sps %d, 롤오프 %.2f, 심볼 %d, 샘플 %d, 기준 수신기 EVM %.4f %% (심볼 %d개)\n", ...
        name, modulation, sps, rolloff, symbols, n, 100 * evm, numel(k));
end

% RRC 계수: 특이점 t = +-1/(4*롤오프)가 샘플에 걸리는 경우(롤오프 0.1, 0.25 전부, 1.0의 sps 4, 8)를 포함한다.
rows = strings(0, 1);
for rolloff = [0.1, 0.25, 0.35, 1.0]
    for sps = [2, 4, 8]
        taps = rcosdesign(rolloff, span, sps, "sqrt");
        rows(end + 1, 1) = "    {""rolloff"": " + num(rolloff) + ", ""sps"": " + sps + ", ""values"": [" + ...
            join(num(taps), ",") + "]}"; %#ok<AGROW>
    end
end
text = [ ...
    "{"
    "  ""generator"": ""rcosdesign(rolloff, span, sps, 'sqrt')"","
    "  ""span"": " + span + ","
    "  ""matlab_release"": """ + release + ""","
    "  ""taps"": ["
    join(rows, "," + newline)
    "  ]"
    "}"];
tapsFile = fullfile(outDir, "rrc-taps.json");
writeBytes(tapsFile, unicode2native(char(join(text, newline) + newline), "UTF-8"), limitBytes);
files = [files; tapsFile];
fprintf("MATLAB %s, 쓴 폴더 %s, 파일 %d개\n", version, outDir, numel(files));
end

function text = num(x)
% 실수를 17자리 유효숫자로(배정밀도 값을 그대로 되살릴 수 있다). 정수 값도 같은 서식이라 1은 "1"이다.
% 열 하나로 돌려준다(compose는 입력의 한 행을 서식 하나로 바꾼다).
text = compose("%.17g", x(:));
end

function writeBytes(file, bytes, limitBytes)
if numel(bytes) > limitBytes
    error("make_viewer_vectors:size", "%s: %d바이트가 한도 %d바이트를 넘음", file, numel(bytes), limitBytes);
end
fid = fopen(file, "w");
if fid < 0
    error("make_viewer_vectors:open", "%s를 열 수 없음", file);
end
closer = onCleanup(@() fclose(fid));
count = fwrite(fid, bytes, "uint8");
if count ~= numel(bytes)
    error("make_viewer_vectors:write", "%s: %d바이트 중 %d바이트만 씀", file, numel(bytes), count);
end
end

function [e, decided, k] = checkSymbols(iq, sps, rolloff, span, points)
% 기준 수신기(tSignalSource와 같은 방법): 에너지 1인 RRC 정합 필터를 지연 보상해 통과시키고
% n = k*sps의 값을 고른다. 양 끝 span/2심볼은 뺀다. 평균 전력으로 크기를 맞춰 가장 가까운 점으로
% 판정하고, 판정한 점으로 복소 이득을 최소제곱으로 맞춘 RMS EVM(성상점 평균 전력 기준)을 낸다.
x = complex(double(iq(:, 1)), double(iq(:, 2)));
h = rcosdesign(rolloff, span, sps, "sqrt");
y = conv(x, h(:));
n = (0:sps:numel(x) - 1).';
z = y(n + span * sps / 2 + 1);
k = n / sps;
keep = k >= span / 2 & k < numel(x) / sps - span / 2;
z = z(keep);
k = k(keep);
g = sqrt(mean(abs(z).^2) / mean(abs(points).^2));
for pass = 1:2 %#ok<NASGU>
    [~, nearest] = min(abs(z / g - points.'), [], 2);
    ref = points(nearest);
    g = (ref' * z) / (ref' * ref);
end
e = sqrt(mean(abs(z / g - ref).^2) / mean(abs(points).^2));
decided = nearest - 1;
end
