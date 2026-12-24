"""Builds the browser version into a new folder that any static web server can serve.

    python tools/build_web.py <new folder>

Needs the wasm32-unknown-unknown target and a wasm-bindgen of the version in Cargo.lock, on the PATH or named by
WASM_BINDGEN.
"""
import gzip, hashlib, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image
from licences import libraries

ROOT = Path(__file__).resolve().parent.parent
# A repository on GitHub takes no file over 100 MB.
PART = 40_000_000


def main():
    os.chdir(ROOT)
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    # Messages in the program name source files: keep this computer's folders out of them.
    homes = {ROOT: "game", Path(os.environ.get("CARGO_HOME") or Path.home() / ".cargo"): "cargo",
             Path(os.environ.get("RUSTUP_HOME") or Path.home() / ".rustup"): "rustup", Path.home(): "home"}
    # The last match wins, so the longest path comes last.
    flags = ["-Ctarget-feature=+simd128"]
    flags += [f"--remap-path-prefix={a}={b}" for a, b in sorted(homes.items(), key=lambda x: len(str(x[0])))]
    # A compiler cache cannot start web-sys's very long command line on Windows.
    env = {**os.environ, "RUSTC_WRAPPER": "", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_BUILD_JOBS": "2",
           "CARGO_ENCODED_RUSTFLAGS": "\x1f".join(flags)}
    target = ROOT / "target/web-build"
    subprocess.run(["cargo", "build", "--profile", "web", "-p", "headcount", "--target", "wasm32-unknown-unknown",
                    "--target-dir", str(target)], env=env, check=True)
    made = target / "bindgen"
    subprocess.run([os.environ.get("WASM_BINDGEN", "wasm-bindgen"), "--target", "web", "--no-typescript",
                    "--remove-producers-section", "--remove-name-section", "--out-dir", str(made), "--out-name", "game",
                    str(target / "wasm32-unknown-unknown/web/headcount.wasm")], check=True)

    native = {**os.environ, "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0"}
    subprocess.run(["cargo", "build", "--release", "-p", "headcount"], env=native, check=True)
    raw = target / "pack.bin"
    subprocess.run([str(ROOT / "target/release/headcount"), "pack", str(raw)], check=True)
    pack = gzip.compress(raw.read_bytes(), 9, mtime=0)

    # Names carry their content, so that a browser never mixes two versions.
    tag = lambda b: hashlib.sha256(b).hexdigest()[:12]
    js, code = (made / "game.js").read_text("utf8"), (made / "game_bg.wasm").read_bytes()
    name = f"game-{tag(js.encode() + code)}"
    (out / f"{name}.js").write_text(js.replace("game_bg.wasm", f"{name}_bg.wasm"), "utf8", newline="\n")
    (out / f"{name}_bg.wasm").write_bytes(code)
    parts = []
    for i in range(0, len(pack), PART):
        parts.append(f"data-{tag(pack)}-{i // PART}.gz")
        (out / parts[-1]).write_bytes(pack[i:i + PART])
    page = (ROOT / "web/index.html").read_text("utf8")
    size = str(round((len(pack) + len(gzip.compress(code))) / 1e6))
    for a, b in (("CODE", name), ("PACK", " ".join(parts)), ("LENGTH", str(len(pack))), ("SIZE", size)):
        page = re.sub(rf"\b{a}(?=\b|_)", b, page)
    (out / "index.html").write_text(page, "utf8", newline="\n")
    Image.open("docs/pictures/captain.jpg").save(out / "view.jpg", quality=86, optimize=True)
    icon = Image.open("assets_src/icon/icon.png")
    icon.resize((64, 64), Image.LANCZOS).save(out / "icon.png")
    for f in ("sign_bold", "ui"):
        shutil.copy(f"assets/fonts/{f}.ttf", out)
    shutil.copy("ASSETS.md", out / "credits.txt")
    shutil.copy("LICENSE", out / "LICENSE.txt")
    (out / "libraries.txt").write_text(libraries("wasm32-unknown-unknown", "the game's program")[0], "utf8", newline="\n")
    for f in sorted(Path("assets/licenses").iterdir()):
        shutil.copy(f, out)
    (out / ".nojekyll").write_bytes(b"")
    for f in sorted(out.iterdir()):
        print(f"{f.stat().st_size / 1e6:8.2f} MB  {f.name}")


main()
