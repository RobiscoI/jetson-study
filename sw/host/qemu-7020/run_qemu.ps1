# Run an ELF on QEMU's Zynq-7000 machine. UART1 appears in this window. Ctrl+C stops it.
#   .\run_qemu.ps1 -Vitis <Vitis 2022.2 folder> -Elf <work folder>\sdr_qemu_slow4.elf [-Base 15000]
param([Parameter(Mandatory)][string]$Vitis, [Parameter(Mandatory)][string]$Elf,
      [string]$Listen = '127.0.0.1', [int]$Base = 15000)
$Elf = (Resolve-Path $Elf).Path
$qemu = Join-Path $Vitis 'data\emulation\qemu_win\qemu\qemu-system-arm.exe'
$nic = 'user,net=192.168.10.0/24,host=192.168.10.1'
foreach ($i in 0..2) { $nic += ",hostfwd=tcp:${Listen}:$($Base + $i)-192.168.10.2:$(5000 + $i)" }
Write-Host "ICD ${Listen}:$Base  control ${Listen}:$($Base + 1)  IQ ${Listen}:$($Base + 2)"
& $qemu -M xilinx-zynq-a9 -m 1024 -display none -monitor none -serial null -serial stdio `
    -nic $nic -kernel $Elf 2> (Join-Path (Split-Path $Elf) 'qemu-stderr.log')
