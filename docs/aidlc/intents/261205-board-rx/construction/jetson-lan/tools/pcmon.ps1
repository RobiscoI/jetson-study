# PC 부하 기록(jetson-lan D4-D6, run-097). 10초마다 CPU 전체 %, mrun.py를 돌리는 python 수, MATLAB 프로세스 수.
# 멈춤 파일이 생기면 끝난다.
param([string]$Out, [string]$Stop)
while (-not (Test-Path $Stop)) {
    $c = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
    $m = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*mrun.py*' }).Count
    $ml = @(Get-Process MATLAB -ErrorAction SilentlyContinue).Count
    Add-Content -Path $Out -Value ("{0} cpu={1} mrun={2} matlab={3}" -f (Get-Date -Format s), $c, $m, $ml) -Encoding utf8
    Start-Sleep -Seconds 10
}
