param([string]$Out, [int]$MaxMinutes = 45, [double]$CpuMax = 20, [double]$MemMinMB = 3000)
# PC가 한가해질 때까지 기다린다: CPU 30초 평균이 CpuMax 이하이고 남은 메모리가 MemMinMB 이상인 것이 두 번 이어지면 끝(종료 0). 시간이 넘으면 종료 1.
$end = (Get-Date).AddMinutes($MaxMinutes); $ok = 0
"start $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss') cpuMax=$CpuMax memMinMB=$MemMinMB" | Out-File -FilePath $Out -Encoding utf8
while ((Get-Date) -lt $end) {
    $c = Get-Counter '\Processor(_Total)\% Processor Time','\Memory\Available MBytes' -SampleInterval 1 -MaxSamples 30
    $cpu = ($c | ForEach-Object { $_.CounterSamples[0].CookedValue } | Measure-Object -Average -Maximum)
    $mem = $c[-1].CounterSamples[1].CookedValue
    $rx = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'mrun[.]py|dsp-orfanidis|Project.Rx' }).Count
    $top = ((Get-Counter '\Process(*)\% Processor Time' -SampleInterval 1 -MaxSamples 1 -ErrorAction SilentlyContinue).CounterSamples | Where-Object { $_.InstanceName -notin '_total','idle' -and $_.Status -eq 0 } | Sort-Object CookedValue -Descending | Select-Object -First 3 | ForEach-Object { "{0}:{1:N0}" -f $_.InstanceName, ($_.CookedValue / [Environment]::ProcessorCount) }) -join ','
    $line = "{0} cpu30s avg {1:N1} max {2:N1} availMB {3:N0} rx {4} top {5}" -f (Get-Date -Format 'HH:mm:ss'), $cpu.Average, $cpu.Maximum, $mem, $rx, $top
    $line | Out-File -FilePath $Out -Append -Encoding utf8
    if ($cpu.Average -le $CpuMax -and $mem -ge $MemMinMB -and $rx -eq 0) { $ok++ } else { $ok = 0 }
    if ($ok -ge 2) { "idle $(Get-Date -Format 'HH:mm:ss')" | Out-File -FilePath $Out -Append -Encoding utf8; Write-Output $line; exit 0 }
}
"timeout $(Get-Date -Format 'HH:mm:ss')" | Out-File -FilePath $Out -Append -Encoding utf8
Write-Output "timeout: $line"; exit 1
