param([string]$Run, [string]$Repo = (Get-Location).Path, [string]$LogFile = '')
# 데스크톱 MATLAB을 새로 띄워 sg_remote(SgApp, UDP 허용 켬, RF 켬)를 돌리고 준비 파일을 기다린다. 저장소 최상위에서 부른다.
# -LogFile을 주면 명령 창에 나온 글(가상 보드의 알림: 밀리초 시각이 붙음)을 그 파일에 남긴다(NFR-09).
# 새로 뜬 MATLAB의 프로세스 번호를 "pids ..." 줄로 알린다(이미 떠 있던 다른 MATLAB과 가리려고).
$cmd = "../../../output/$Run/sgcmd.txt"
$ready = Join-Path $Repo "output\$Run\sgcmd.txt.ready"
if (Test-Path $ready) { Remove-Item $ready }
$before = @(Get-Process MATLAB -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$r = "cd sw/host/matlab-sg; addpath('../../../docs/aidlc/intents/261205-udp-data/construction/tools'); sg_remote('$cmd')"
$margs = @('-sd', "`"$Repo`"", '-r', "`"$r`"")
if ($LogFile -ne '') { $margs += @('-logfile', "`"$LogFile`"") }
Start-Process -FilePath (Join-Path $env:ProgramFiles "MATLAB\R2026b\bin\matlab.exe") -ArgumentList $margs
"matlab started $(Get-Date -Format 'HH:mm:ss')"
$t0 = Get-Date
while (-not (Test-Path $ready) -and ((Get-Date) - $t0).TotalSeconds -lt 420) { Start-Sleep -Seconds 1 }
$new = @(Get-Process MATLAB -ErrorAction SilentlyContinue | ForEach-Object { $_.Id } | Where-Object { $before -notcontains $_ })
"pids $($new -join ' ')"
if (Test-Path $ready) { "ready $((Get-Item $ready).LastWriteTime.ToString('HH:mm:ss'))"; exit 0 } else { "not ready"; exit 1 }
