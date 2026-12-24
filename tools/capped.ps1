# Runs CAP_EXE with the arguments in CAP_ARGS under a memory cap and a wall limit; the whole process tree ends with it.
param([int]$WallSec = 900, [long]$MemBytes = 6GB)
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public static class JobCap {
  [StructLayout(LayoutKind.Sequential)] struct Basic { public long a, b; public uint Flags; public UIntPtr min, max; public uint ap; public UIntPtr aff; public uint pc, sc; }
  [StructLayout(LayoutKind.Sequential)] struct Io { public ulong a, b, c, d, e, f; }
  [StructLayout(LayoutKind.Sequential)] struct Ext { public Basic Basic; public Io Io; public UIntPtr ProcessMemory, JobMemory, PeakProcess, PeakJob; }
  [DllImport("kernel32.dll")] static extern IntPtr CreateJobObject(IntPtr a, string n);
  [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr j, int c, ref Ext i, int l);
  [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
  public static IntPtr Make(long memory) {
    IntPtr j = CreateJobObject(IntPtr.Zero, null);
    Ext e = new Ext(); e.Basic.Flags = 0x2000 | 0x200; e.JobMemory = (UIntPtr)(ulong)memory;
    if (!SetInformationJobObject(j, 9, ref e, Marshal.SizeOf(typeof(Ext)))) throw new Exception("no memory cap");
    return j;
  }
  public static void Add(IntPtr j, IntPtr p) { if (!AssignProcessToJobObject(j, p)) throw new Exception("not capped"); }
}
"@
$job = [JobCap]::Make($MemBytes)
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = $env:CAP_EXE; $start.Arguments = $env:CAP_ARGS; $start.UseShellExecute = $false
$start.WorkingDirectory = (Get-Location).Path
$p = [System.Diagnostics.Process]::Start($start)
try { [JobCap]::Add($job, $p.Handle) } catch { $p.Kill(); throw }
if (-not $p.WaitForExit($WallSec * 1000)) { try { $p.Kill() } catch {}; Write-Output "stopped at the wall limit"; exit 124 }
exit $p.ExitCode
