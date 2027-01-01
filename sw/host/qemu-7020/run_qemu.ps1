# Run an ELF on QEMU's Zynq-7000 machine. UART1 appears in this window. Ctrl+C stops it.
#   .\run_qemu.ps1 -Vitis <Vitis 2022.2 folder> -Elf <work folder>\sdr_qemu_slow4.elf [-Base 15000] [-Waveform <file.iq16>]
# -Waveform: int16 little-endian I, Q of one channel, a multiple of 256 KiB (make_waveform.m). Without it the board sends tones.
param([Parameter(Mandatory)][string]$Vitis, [Parameter(Mandatory)][string]$Elf,
      [string]$Listen = '127.0.0.1', [int]$Base = 15000, [string]$Waveform)
$Elf = (Resolve-Path $Elf).Path
$qemu = Join-Path $Vitis 'data\emulation\qemu_win\qemu\qemu-system-arm.exe'
$nic = 'user,net=192.168.10.0/24,host=192.168.10.1'
foreach ($i in 0..2) { $nic += ",hostfwd=tcp:${Listen}:$($Base + $i)-192.168.10.2:$(5000 + $i)" }
$wave = @()
if ($Waveform) {
    # The addresses and the mark must match WAVE_IQ, WAVE_INFO and WAVE_MARK in qemu_board.c. DDR ends at 0x40000000.
    $file = Get-Item $Waveform -ErrorAction Stop
    $blocks = $file.Length / 256KB
    if ($file.Length % 256KB -or $blocks -lt 1 -or $blocks -gt 3068) {
        throw "$($file.Name) is $($file.Length) bytes. It must be 1 to 3068 blocks of 262144 bytes."
    }
    $wave = '-device', "loader,file=$($file.FullName -replace ',', ',,'),addr=0x10100000,force-raw=on",
            '-device', 'loader,addr=0x10000000,data=0x36315149,data-len=4',
            '-device', "loader,addr=0x10000004,data=$blocks,data-len=4"
}
Write-Host "ICD ${Listen}:$Base  control ${Listen}:$($Base + 1)  IQ ${Listen}:$($Base + 2)"
& $qemu -M xilinx-zynq-a9 -m 1024 -display none -monitor none -serial null -serial stdio `
    -nic $nic $wave -kernel $Elf 2> (Join-Path (Split-Path $Elf) 'qemu-stderr.log')
