param([string]$Run, [string]$Repo = (Get-Location).Path)
# 데스크톱 MATLAB을 새로 띄워 sg_remote(SgApp, UDP 허용 켬, RF 켬)를 돌리고 준비 파일을 기다린다. 저장소 최상위에서 부른다.
$cmd = "../../../output/$Run/sgcmd.txt"
$ready = Join-Path $Repo "output\$Run\sgcmd.txt.ready"
if (Test-Path $ready) { Remove-Item $ready }
$r = "cd sw/host/matlab-sg; addpath('../../../docs/aidlc/intents/261205-udp-data/construction/tools'); sg_remote('$cmd')"
Start-Process -FilePath (Join-Path $env:ProgramFiles "MATLAB\R2026b\bin\matlab.exe") -ArgumentList '-sd', "`"$Repo`"", '-r', "`"$r`""
"matlab started $(Get-Date -Format 'HH:mm:ss')"
$t0 = Get-Date
while (-not (Test-Path $ready) -and ((Get-Date) - $t0).TotalSeconds -lt 420) { Start-Sleep -Seconds 1 }
if (Test-Path $ready) { "ready $((Get-Item $ready).LastWriteTime.ToString('HH:mm:ss'))"; exit 0 } else { "not ready"; exit 1 }
