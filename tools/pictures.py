"""The pictures in README.md, every one taken from the running game: python tools/pictures.py

The game plays itself through ordinary input and is photographed on the way. Writes docs/pictures/.
"""
import os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MOMENTS = {
    "ch1": ("I  ARRIVALS", ["tunnel_lit+1.5", "gate_porter_reaches+0.6", "host_greets+2", "porter_clamped+0.5"]),
    "ch2": ("II  PROMENADE", ["ch2_has_cutter+-0.3", "usher1_jammed+0.4", "ch2_balcony+4", "ch2_reveal+2"]),
    "ch3": ("III  INFIRMARY", ["c3_orderly_warned+1.5", "c3_matron_start+2", "c3_matron_reaching+4", "c3_vented+1"]),
    "ch4": ("IV  MUSTER", ["c4_saw_crawler+0.5", "c4_all_in+3", "c4_muster+4", "c4_hunt+2"]),
    "ch5": ("V  DEPARTURE", ["garden_seated+1.6", "bridge_reached+2", "bridged01+1.5#30.9,1.62,58.0,181,-2", "last_turn+4.5"]),
}
SINGLE = {
    "arrivals": ("ch1", "porter_comes+8.2#1.2,1.64,-29.6,-25,6"),
    "gate-12": ("ch1", "noticed_case+17#2.05,1.62,-0.35,-137,-12"),
    "matron": ("ch3", "c3_matron_reaching+4#54.84,25.66,-85.11,351,8"),
    "captain": ("ch5", "bridged01+1.5#30.9,1.62,58.0,181,-2"),
}


def main():
    os.chdir(ROOT)
    out, tmp = Path("docs/pictures"), Path("tmp/pictures")
    out.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=True)
    exe = ROOT / "target/release/headcount"
    run = lambda *a: subprocess.run([str(exe), *map(str, a)], check=True, capture_output=True, timeout=300)
    shots = {}
    for level, (_, moments) in MOMENTS.items():
        want = moments + [w for l, w in SINGLE.values() if l == level]
        run("snap", level, tmp / level, *want)
        shots.update({(level, w): Image.open(f"{tmp / level}{i}.png").convert("RGB") for i, w in enumerate(want)})
    for name, key in SINGLE.items():
        shots[key].save(out / f"{name}.jpg", quality=88, optimize=True)
    run("pages", "ch5", tmp / "kit", "1920x1080", "0", "tmp/saves", "kit")
    Image.open(f"{tmp / 'kit'}0.png").convert("RGB").save(out / "field-kit.jpg", quality=88, optimize=True)
    # Two contact sheets: a row of four moments for each chapter.
    font = ImageFont.truetype("assets/fonts/sign_bold.ttf", 26)
    w, h, gap, head = 600, 338, 8, 44
    for n, chapters in ((1, ["ch1", "ch2", "ch3"]), (2, ["ch4", "ch5"])):
        sheet = Image.new("RGB", (4 * w + 5 * gap, len(chapters) * (h + head) + gap), (12, 11, 10))
        d = ImageDraw.Draw(sheet)
        for r, level in enumerate(chapters):
            title, moments = MOMENTS[level]
            y = r * (h + head)
            d.text((gap + 4, y + 8), title, (245, 181, 46), font=font)
            for c, m in enumerate(moments):
                sheet.paste(shots[(level, m)].resize((w, h), Image.LANCZOS), (gap + c * (w + gap), y + head))
        sheet.save(out / f"chapters-{n}.jpg", quality=86, optimize=True)


main()
