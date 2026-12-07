# 261205-udp-data 3.5·4.2 측정용 도구(제품 코드 아님, 3.5 질문 Q6 A). 제목에 Title이 들어간 창 하나를 PNG로 갈무리한다(FR-03).
# MATLAB 밖에서 찍어 SG의 timer를 멈추지 않는다. MATLAB의 exportapp는 SG 창을 찍는 동안 MATLAB을 약 0.5초 멈춰,
# UDP로 보내던 SG가 그만큼 건너뛰었다(2026-12-07 PC 안 도구 확인, output/pc-run-udp37).
# PrintWindow(PW_RENDERFULLCONTENT)로 찍는 방법은 같은 저장소의 작업 261205-board-rx가 쓴 output/run-076/shot.ps1을 따랐다.
#   powershell -NoProfile -ExecutionPolicy Bypass -File sg_window_shot.ps1 -Out output/run-092/sg-t4.png [-Title "MATLAB SG"]
param([Parameter(Mandatory = $true)][string]$Out, [string]$Title = "MATLAB SG")
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class SgShot {
  public delegate bool EnumProc(IntPtr h, IntPtr p);
  [StructLayout(LayoutKind.Sequential)] public struct R { public int L, T, Rt, B; }
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr p);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  public static List<IntPtr> Find(string part, List<string> titles) {
    var found = new List<IntPtr>();
    EnumWindows((h, p) => {
      if (IsWindowVisible(h)) {
        var sb = new StringBuilder(512);
        GetWindowText(h, sb, 512);
        var t = sb.ToString();
        if (t.Contains(part)) { found.Add(h); titles.Add(t); }
      }
      return true;
    }, IntPtr.Zero);
    return found;
  }
}
"@
[void][SgShot]::SetProcessDPIAware()   # 화면 배율이 100%가 아니어도 창 전체를 찍는다
$titles = New-Object 'System.Collections.Generic.List[string]'
$found = [SgShot]::Find($Title, $titles)
if ($found.Count -ne 1) { "찾은 창 $($found.Count)개: $($titles -join ' / ')"; exit 1 }
$h = $found[0]
$r = New-Object SgShot+R
[void][SgShot]::GetWindowRect($h, [ref]$r)
$w = $r.Rt - $r.L; $hh = $r.B - $r.T
if ($w -le 0 -or $hh -le 0) { "창 크기가 0: 최소화돼 있을 수 있음"; exit 1 }
$bmp = New-Object System.Drawing.Bitmap($w, $hh)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$dc = $g.GetHdc()
$ok = [SgShot]::PrintWindow($h, $dc, 2)
$g.ReleaseHdc($dc); $g.Dispose()
$path = [System.IO.Path]::GetFullPath($Out)
$bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
"갈무리: '$($titles[0])' $w x $hh, PrintWindow=$ok, $(Get-Date -Format o)"
