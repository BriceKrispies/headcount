"""Build the release folder and its zip under dist/: python tools/package.py

The folder holds everything the game needs; nothing in it points back at this source tree.
"""
import os, pathlib, re, shutil, subprocess, sys, zipfile
from licences import libraries
ROOT = pathlib.Path(__file__).resolve().parent.parent; os.chdir(ROOT)
# The shipped program carries no path of this machine and needs no runtime installed; it has a target folder of its own.
home = os.environ.get("CARGO_HOME") or str(pathlib.Path.home() / ".cargo"); rustup = os.environ.get("RUSTUP_HOME") or str(pathlib.Path.home() / ".rustup")
flags = [f"--remap-path-prefix={a}={b}" for a, b in ((str(ROOT), "headcount"), (home, "cargo"), (rustup, "rustup"))] + ["-Ctarget-feature=+crt-static", "-Clink-arg=/PDBALTPATH:%_PDB%", "-Cstrip=symbols"]
env = dict(os.environ, CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="2", CARGO_TARGET_DIR=str(ROOT / "target" / "package"), CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))
subprocess.run(["cargo", "build", "--release", "--locked", "-p", "headcount"], check=True, env=env)
version = re.search(r'^version = "([^"]+)"', open("Cargo.toml", encoding="utf8").read(), re.M).group(1)
name = f"HEADCOUNT-{version}-windows"; out = ROOT / "dist" / name
if out.exists(): sys.exit(f"{out} exists already; move it away or raise the version in Cargo.toml")
exe = ROOT / "target" / "package" / "release" / "headcount.exe"; raw = exe.read_bytes().lower()
for secret in (str(pathlib.Path.home()), str(ROOT)):
    for text in (secret, secret.replace("\\", "/")):
        if text.lower().encode() in raw: sys.exit(f"the program still contains {text}")
for dll in (b"vcruntime140", b"msvcp140"):
    if dll in raw: sys.exit(f"the program still needs {dll.decode()}")
out.mkdir(parents=True); shutil.copy2(exe, out / "HEADCOUNT.exe")
shutil.copytree("assets", out / "assets", ignore=shutil.ignore_patterns("provenance*.json", "*.log"))

text, count, bare = libraries("x86_64-pc-windows-msvc", "HEADCOUNT.exe")
(out / "THIRD-PARTY-LICENSES.txt").write_text(text, encoding="utf8")
shutil.copy2("LICENSE", out / "LICENSE.txt"); shutil.copy2("ASSETS.md", out / "CREDITS.txt"); shutil.copy2("docs/PLAYER_README.txt", out / "README.txt")
z = out.parent / f"{name}.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as f:
    for p in sorted(out.rglob("*")):
        if p.is_file(): f.write(p, p.relative_to(out.parent))
size = lambda p: sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) >> 20
print(f"{out}: {size(out)} MiB; {z.name}: {z.stat().st_size >> 20} MiB; {count} libraries, {len(bare)} without a licence file of their own:")
print("\n".join("  " + b for b in bare))
