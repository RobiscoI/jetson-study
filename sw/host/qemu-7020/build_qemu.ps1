# Build the team 7020 firmware for QEMU. The team repository is only read (git archive).
#   .\build_qemu.ps1 -SdrRepo <SDR repo> -Vitis <Vitis 2022.2 folder> -Work <short folder> [-Slow 4]
# Everything that is built goes to -Work, nothing is written into this repository.
param([Parameter(Mandatory)][string]$SdrRepo, [Parameter(Mandatory)][string]$Vitis,
      [Parameter(Mandatory)][string]$Work, [string]$Ref = 'origin/main', [int]$Slow = 1)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
New-Item -ItemType Directory -Force $Work | Out-Null
$Work = (Resolve-Path $Work).Path.TrimEnd('\')
# Vitis creates very long paths and Windows stops at 260 characters. 60 is a safe guess, not a measured limit.
if ($Work.Length -gt 60) { throw "Work folder path is too long ($($Work.Length) characters). Use a short one." }
$ws   = Join-Path $Work 'ws'
$app  = Join-Path $ws 'sdr'
$bsp  = Join-Path $ws 'system_top\export\system_top\sw\system_top\standalone_ps7_cortexa9_0'
$gcc  = Join-Path $Vitis 'gnu\aarch32\nt\gcc-arm-none-eabi\bin\arm-none-eabi-gcc.exe'

function Run([string]$name, [scriptblock]$body) {
    # Native tools write warnings to stderr; judge them by the exit code only.
    $ErrorActionPreference = 'Continue'
    & $body *> (Join-Path $Work "$name.log")
    if ($LASTEXITCODE) { throw "$name failed. See $name.log in the work folder" }
    Write-Host "[ok] $name"
}

if (-not (Test-Path $app)) {                                      # 1. copy the source
    New-Item -ItemType Directory -Force $ws | Out-Null
    $tar = Join-Path $ws 'src.tar'
    Run 'copy-source' { git -C $SdrRepo archive -o $tar "${Ref}:vivado_project/sdr/vitis" }
    Run 'unpack' { & "$env:SystemRoot\System32\tar.exe" -xf $tar -C $ws }
    Remove-Item $tar
    Remove-Item -Recurse -Force (Join-Path $ws 'system_top')      # built on another PC
    git -C $SdrRepo rev-parse $Ref | Set-Content (Join-Path $Work 'source-commit.txt')
}
if (-not (Test-Path (Join-Path $bsp 'bsplib\lib\liblwip4.a'))) { # 2. BSP + lwIP, about 1 minute
    Run 'bsp' { & "$Vitis\bin\xsct.bat" "$here\make_bsp.tcl" ("$ws\system_top.xsa" -replace '\\','/') ($ws -replace '\\','/') }
    if (-not (Test-Path (Join-Path $bsp 'bsplib\lib\liblwip4.a'))) { throw 'bsp failed. See bsp.log in the work folder' }
}
Run 'team-build' { & powershell -NoProfile -ExecutionPolicy Bypass -File "$app\tools\build.ps1" -VitisRoot $Vitis }  # 3. sdr.elf

$cpu = '-mcpu=cortex-a9', '-mfpu=vfpv3', '-mfloat-abi=hard'       # 4. fake board layer
$obj = Join-Path $app 'Debug\manual_objects'
Run 'qemu-board' {
    & $gcc @cpu -g3 -O2 -std=gnu11 -Wall -Wextra -ffunction-sections -fdata-sections -DXILINX_PLATFORM `
        "-DSDR_STREAM_RING_BLOCKS=256" "-DQEMU_SLOW=$Slow" "-I$bsp\bspinclude\include" `
        "-I$app\src\board" "-I$app\src" "-I$app\src\no-OS" -c "$here\qemu_board.c" -o "$ws\qemu_board.o"
}
$objects = @(Get-ChildItem "$obj\*.o" | Where-Object Name -ne 'rx_board.c.o') + @(Get-ChildItem "$obj\board\*.o")
$elf = Join-Path $Work ('sdr_qemu' + $(if ($Slow -gt 1) { "_slow$Slow" }) + '.elf')
Run 'link' {                                                      # 5. no-OS and rx_board are left out
    & $gcc @cpu "-specs=$app\src\Xilinx.spec" "-T$app\src\lscript.ld" "-L$bsp\bsplib\lib" '-Wl,--gc-sections' `
        '-Wl,-build-id=none' '-Wl,--wrap=Xil_DCacheFlushRange' -o $elf @($objects.FullName) "$ws\qemu_board.o" `
        '-Wl,--start-group' -llwip4 -lxil -lgcc -lc -lm '-Wl,--end-group'
}
Copy-Item (Join-Path $app 'Debug\sdr.elf') (Join-Path $Work 'sdr_team.elf') -Force
Get-ChildItem "$Work\*.elf" | Select-Object Name, Length | Format-Table -AutoSize
