param([string]$Out, [int]$Seconds = 240, [int]$StepMs = 20, [string]$Address = '192.168.55.100', [int]$NicEvery = 10)
# 4.2 NFR-09(PC): SG가 UDP를 언제까지 보냈는지 MATLAB 밖에서 본다. 약 20 ms마다 한 줄:
#   PC 시계(UTC, 1970년부터의 ms), PC 전체의 UDP 송신 데이터그램 수(IPv4), USB 네트워크 어댑터의 상태와 보낸 바이트.
# 어댑터는 시작할 때 주소($Address)로 찾아 Id로 따라간다. 케이블이 뽑혀 어댑터가 사라지면 상태 칸이 gone이 된다.
# 어댑터 목록을 읽는 일은 무거워서(한 번에 수십 ms) $NicEvery번에 한 번만 하고, 그 사이의 줄에는 앞의 값을 다시 적는다.
# UDP 수는 PC 전체의 값이라 다른 프로그램의 것도 섞인다(SG는 1 MS/s에서 초당 약 2,800개).
$ni = [System.Net.NetworkInformation.NetworkInterface]
$id = $null; $desc = ''
foreach ($a in $ni::GetAllNetworkInterfaces()) {
    foreach ($u in $a.GetIPProperties().UnicastAddresses) { if ($u.Address.ToString() -eq $Address) { $id = $a.Id; $desc = $a.Description } }
}
$w = New-Object System.IO.StreamWriter($Out, $false, (New-Object System.Text.UTF8Encoding($false)))
$w.AutoFlush = $true
$w.WriteLine("# adapter $desc started $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss.fffzzz')")
$w.WriteLine('time_ms udp_sent nic_status nic_bytes_sent')
$ipg = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties()
$end = [DateTime]::UtcNow.AddSeconds($Seconds)
$k = 0; $st = 'gone'; $bytes = -1
while ([DateTime]::UtcNow -lt $end) {
    $t = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    $udp = $ipg.GetUdpIPv4Statistics().DatagramsSent
    if ($k % $NicEvery -eq 0) {
        $st = 'gone'; $bytes = -1
        foreach ($a in $ni::GetAllNetworkInterfaces()) {
            if ($a.Id -eq $id) { $st = $a.OperationalStatus; try { $bytes = $a.GetIPv4Statistics().BytesSent } catch { $bytes = -1 } }
        }
    }
    $k++
    $w.WriteLine("$t $udp $st $bytes")
    Start-Sleep -Milliseconds $StepMs
}
$w.Close()
