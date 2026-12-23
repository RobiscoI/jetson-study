param([string]$Title = "MATLAB SG", [switch]$Off)
Add-Type @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class SgTop {
  public delegate bool EnumProc(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr p);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  public static List<IntPtr> Find(string part, List<string> titles) {
    var found = new List<IntPtr>();
    EnumWindows((h, p) => { if (IsWindowVisible(h)) { var sb = new StringBuilder(512); GetWindowText(h, sb, 512); var t = sb.ToString(); if (t.Contains(part)) { found.Add(h); titles.Add(t); } } return true; }, IntPtr.Zero);
    return found;
  }
}
"@
$titles = New-Object 'System.Collections.Generic.List[string]'
$found = [SgTop]::Find($Title, $titles)
# 창이 아직 안 보이면 최대 20초 기다린다(MATLAB이 빨리 뜬 회차에서 준비 파일이 창보다 먼저 생김)
$tries = 0
while ($found.Count -eq 0 -and $tries -lt 20) { Start-Sleep -Seconds 1; $tries++; $titles.Clear(); $found = [SgTop]::Find($Title, $titles) }
if ($found.Count -ne 1) { "찾은 창 $($found.Count)개: $($titles -join ' / ')"; exit 1 }
$after = if ($Off) { [IntPtr](-2) } else { [IntPtr](-1) }   # HWND_NOTOPMOST / HWND_TOPMOST
$ok = [SgTop]::SetWindowPos($found[0], $after, 0, 0, 0, 0, 0x0013)   # SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE
"$(Get-Date -Format 'HH:mm:ss') '$($titles[0])' topmost=$(-not $Off) ok=$ok"
