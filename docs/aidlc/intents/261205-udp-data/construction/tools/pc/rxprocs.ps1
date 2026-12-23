param([string]$Out, [string]$Label)
$n = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'mrun[.]py|dsp-orfanidis|Project.Rx' }).Count
"rx $Label`: $n $(Get-Date -Format 'HH:mm:ss')" | Out-File -FilePath $Out -Append -Encoding utf8
