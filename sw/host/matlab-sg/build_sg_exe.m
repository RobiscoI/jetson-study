function info = build_sg_exe(options)
% build_sg_exe  SG를 Windows 실행 파일(sg.exe)로 만든다(MATLAB Compiler). sg-exe 설계 3.1 "빌드 스크립트".
%
%   build_sg_exe                         저장소의 build/sg-exe/에 sg.exe와 BUILD-INFO.txt를 만든다
%   build_sg_exe(OutputDir="out/sg")    다른 폴더에 만든다
%   info = build_sg_exe(...)             BUILD-INFO.txt에 적은 값(구조체)
%   matlab -batch "cd sw/host/matlab-sg; build_sg_exe"
%
% - 시작 함수는 sg_main.m이고 콘솔이 없는 Windows 프로그램으로 만든다(compiler.build.standaloneWindowsApplication).
% - BUILD-INFO.txt: 빌드한 소스의 커밋, sw/host/matlab-sg/에 커밋하지 않은 변경이 있는지(dirty)와 그 파일,
%   MATLAB과 MATLAB Compiler의 판, 만든 시각, sg.exe의 크기와 SHA-256, 필요한 런타임 구성.
% - 커밋하지 않은 변경이 있으면 경고를 출력하고 dirty로 적는다(빌드는 한다).
% - 결과 폴더(build/)는 커밋하지 않는다. 이전의 sg.exe와 BUILD-INFO.txt는 빌드 전에 지운다(빌드가 실패했는데 옛
%   파일이 남아 새것처럼 보이지 않게).
% - 빌드 뒤에 MATLAB Compiler가 적은 "필요한 런타임 구성"(buildresult.json)에 SG가 쓰는 두 툴박스(Signal
%   Processing Toolbox, Communications Toolbox)가 있는지 본다. 없으면 sg.exe를 지우고 build_sg_exe:missingProducts
%   오류를 낸다. 오래 켜 둔 MATLAB 창에서 빌드했을 때 그 목록이 기본 3개로만 나온 적이 있고(원인 모름), 그런 실행
%   파일 하나는 디지털 변조를 켰을 때 전송이 오지 않고 Error 창이 떴다(sg-exe 측정 기록 "발견한 것" 1. 목록에서
%   빠진 것이 그 원인인지는 확인하지 않았다). 새로 띄운 MATLAB(위의 matlab -batch)에서 빌드한다.
% - 실행에는 MATLAB R2026b(또는 같은 판의 MATLAB Runtime)가 필요하다. README의 "실행 파일로 쓰기"를 본다.
% 필요한 것: MATLAB Compiler, git(커밋을 읽는 데 씀. 없으면 "알 수 없음"으로 적는다).
arguments
    options.OutputDir (1,1) string = ""
end
here = string(fileparts(mfilename("fullpath")));
repo = fileparts(fileparts(fileparts(here)));
outputDir = options.OutputDir;
if outputDir == ""
    outputDir = fullfile(repo, "build", "sg-exe");
end
exeFile = fullfile(outputDir, "sg.exe");
infoFile = fullfile(outputDir, "BUILD-INFO.txt");

info = struct();
[info.Commit, info.Dirty, info.DirtyFiles] = sourceVersion(repo);
if info.Dirty
    warning("build_sg_exe:dirty", "sw/host/matlab-sg/에 커밋하지 않은 변경이 있습니다(BUILD-INFO.txt에 dirty로 적습니다):\n%s", ...
        strjoin("  " + info.DirtyFiles, newline));
end

for old = [exeFile, infoFile, fullfile(outputDir, "buildresult.json")]
    if isfile(old)
        delete(old);
    end
end
if ~any(strcmpi(strsplit(path, pathsep), here))
    addpath(here);                              % 시작 함수가 쓰는 클래스와 패키지를 찾게 한다
    restorePath = onCleanup(@() rmpath(here));
end
started = tic;
compiler.build.standaloneWindowsApplication(fullfile(here, "sg_main.m"), ...
    OutputDir = outputDir, ExecutableName = "sg");
info.BuildSeconds = toc(started);
if ~isfile(exeFile)
    error("build_sg_exe:noExe", "빌드가 끝났는데 %s가 없습니다.", exeFile);
end
info.RuntimeProducts = runtimeProducts(outputDir);
needed = ["Signal Processing Toolbox", "Communications Toolbox"];
missing = needed(arrayfun(@(name) ~any(contains(info.RuntimeProducts, name)), needed));
if ~isempty(missing)
    delete(exeFile);
    error("build_sg_exe:missingProducts", ...
        "빌드 결과의 필요한 런타임 구성에 %s가 없습니다(적힌 것: %s). 이런 실행 파일은 디지털 변조에서 오류가 난 " + ...
        "적이 있어 지웠습니다. MATLAB을 새로 띄워 다시 빌드하십시오: matlab -batch ""cd sw/host/matlab-sg; build_sg_exe""", ...
        strjoin(missing, ", "), strjoin(info.RuntimeProducts, ", "));
end

compilerVersion = ver("compiler");
file = dir(exeFile);
info.Matlab = string(version);
info.Compiler = sprintf("MATLAB Compiler %s", compilerVersion.Version);
info.Built = string(datetime("now", TimeZone = "local", Format = "yyyy-MM-dd'T'HH:mm:ssXXX"));
info.ExeBytes = file.bytes;
info.ExeSha256 = sha256(exeFile);
info.OutputDir = outputDir;

lines = [
    "SG 실행 파일 (sw/host/matlab-sg/build_sg_exe.m이 만듦)"
    "commit: " + info.Commit
    "dirty: " + string(info.Dirty)
    "dirty files: " + strjoin(info.DirtyFiles, ", ")
    "matlab: " + info.Matlab
    "compiler: " + info.Compiler
    "built: " + info.Built
    "sg.exe bytes: " + info.ExeBytes
    "sg.exe sha256: " + info.ExeSha256
    "runtime products: " + strjoin(info.RuntimeProducts, ", ")
    ];
writelines(lines, infoFile, Encoding = "UTF-8");
fprintf("%s\n", lines);
shown = outputDir;
if startsWith(shown, repo + filesep)
    shown = extractAfter(shown, strlength(repo) + 1);     % 저장소 안이면 저장소 기준 경로로 보인다
end
fprintf("빌드 %.1f s. 결과: %s\n", info.BuildSeconds, shown);
end

function [commit, dirty, files] = sourceVersion(repo)
% 저장소의 커밋과 sw/host/matlab-sg/의 커밋하지 않은 변경(추적하지 않는 파일 포함)
commit = "알 수 없음";
dirty = true;
files = "git을 실행하지 못함";
[status, out] = system(sprintf('git -C "%s" rev-parse HEAD', repo));
if status ~= 0
    return
end
commit = string(strtrim(out));
[status, out] = system(sprintf('git -C "%s" status --porcelain -- sw/host/matlab-sg', repo));
if status ~= 0
    return
end
files = strip(splitlines(string(strtrim(out))));
files = files(files ~= "")';
dirty = ~isempty(files);
if ~dirty
    files = strings(1, 0);
end
end

function names = runtimeProducts(outputDir)
% MATLAB Compiler가 buildresult.json에 적은 "필요한 런타임 구성"의 이름들
names = strings(1, 0);
file = fullfile(outputDir, "buildresult.json");
if ~isfile(file)
    return
end
result = jsondecode(fileread(file));
if isfield(result, "RuntimeDependencies") && ~isempty(result.RuntimeDependencies)
    names = reshape(string({result.RuntimeDependencies.DisplayName}), 1, []);
end
end

function hex = sha256(file)
NET.addAssembly("System");
hasher = System.Security.Cryptography.SHA256.Create();
cleanup = onCleanup(@() hasher.Dispose());
digest = uint8(hasher.ComputeHash(System.IO.File.ReadAllBytes(char(file))));
hex = lower(string(reshape(dec2hex(digest, 2)', 1, [])));
end
