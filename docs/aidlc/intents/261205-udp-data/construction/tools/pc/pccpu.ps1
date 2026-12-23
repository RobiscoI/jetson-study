param([string]$Out, [int]$N = 70)
"time cpu_total_pct avail_mb" | Out-File -FilePath $Out -Encoding utf8
Get-Counter '\Processor(_Total)\% Processor Time','\Memory\Available MBytes' -SampleInterval 1 -MaxSamples $N | ForEach-Object {
  "{0} {1:N1} {2:N0}" -f $_.Timestamp.ToString('HH:mm:ss'), $_.CounterSamples[0].CookedValue, $_.CounterSamples[1].CookedValue | Out-File -FilePath $Out -Append -Encoding utf8 }
