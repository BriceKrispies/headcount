"""Run a Blender script with a memory cap, a wall limit and a machine-wide limit of two Blenders.

python tools/blend.py assets_src/blender/weapons.py [names...] [--preview]     (arguments after the script go to it)
"""
import glob, msvcrt, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = os.environ.get("HC_BLENDER") or next(iter(glob.glob(os.path.expanduser("~/tools/blender-4.5*/blender.exe"))), "blender")
def slot():
    d = os.path.join(ROOT, "tmp"); os.makedirs(d, exist_ok=True); told = False
    while True:
        for i in range(2):
            f = open(os.path.join(d, f"blender-slot-{i}.lock"), "a+")
            try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); return f
            except OSError: f.close()
        if not told: print("waiting for a Blender slot", flush=True); told = True
        time.sleep(1)
def main():
    script, *rest = sys.argv[1:]; keep = slot(); t = time.time()
    args = ["-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "3", "--python", os.path.abspath(script), "--", *rest]
    env = dict(os.environ, CAP_EXE=BLENDER, CAP_ARGS=subprocess.list2cmdline(args), PYTHONPATH="")
    p = subprocess.run(["pwsh", "-NoProfile", "-File", os.path.join(ROOT, "tools", "capped.ps1"), "-WallSec", os.environ.get("HC_WALL", "540"), "-MemBytes", str(5 << 30)], env=env, capture_output=True, text=True, errors="replace", cwd=ROOT)
    skip = ("Fra:", "Info: Saved", "Read prefs", "Saved:", "Time:", "Blender 4", "Blender quit")
    print("\n".join(l for l in (p.stdout + p.stderr).splitlines() if l.strip() and not l.strip().startswith(skip))[-6000:]); print(f"[{time.time() - t:.1f}s, exit {p.returncode}]"); keep.close(); sys.exit(p.returncode)
main()
