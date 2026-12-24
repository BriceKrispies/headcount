"""The balance between sounds, written into assets/data/sounds.json. Run after build_sounds.py; safe to run again.

Loud things are turned down rather than quiet ones up: every file already peaks near -3 dB. Variants of one sound are
matched by their loudest tenth of a second, so that no single footstep stands out."""
import array, json, math, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "assets/data/sounds.json"
GAIN = {
    "porter_servo": 0.4, "porter_click": 1.3, "matron_servo": 0.4, "matron_needle": 1.4, "cutter_empty": 0.4,
    "captain_horn": 0.55, "flap_run_loop": 1.4, "mod_fit": 2.0, "mod_remove": 2.0, "pickup": 0.9,
    "ui_deny": 0.8, "step_rubber": 0.65, "step_metal": 1.35, "step_wet": 0.85, "radio_bed_loop": 0.45, "tape_bed_loop": 0.5,
    # measured over a whole run with tools/loudness.py
    "heartbeat": 0.4, "lift_start": 0.4, "tape_start": 0.45, "tape_stop": 0.6, "cutter_start": 0.45, "cutter_stop": 0.6,
    "captain_arm": 0.65, "amb_tender": 0.5, "matron_feed_loop": 0.35, "hurt": 0.75, "bolt_rack": 0.7, "bolt_fire": 0.85,
    "breath_low_air_loop": 0.6, "paper": 0.6, "item_drop": 0.6,
    # what must be remembered
    "carousel_loop": 3.0, "carousel_seam": 2.6, "carousel_start": 2.0, "carousel_stop": 2.0, "flap_storm": 3.0, "amb_arrivals": 0.5,
    "porter_rail_loop": 1.7, "porter_die": 1.5, "captain_die": 1.8, "captain_pulse": 1.3,
}
VARY = {k: 0.04 for k in ("porter_click", "usher_alert", "flap_settle", "cutter_start", "cutter_stop", "trolley_impact",
        "captain_pulse", "captain_slam", "captain_arm", "captain_shutter", "door_slide_open", "door_slide_close",
        "door_hinge_open", "door_hinge_close", "relay_click", "flare_fire", "bolt_fire", "carousel_seam")}


def loudest(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = array.array("h", raw)
    n = 1600
    return max(math.sqrt(sum(x * x for x in a[i:i + n]) / n) for i in range(0, max(1, len(a) - n // 2), n // 2)) or 1.0


table = json.loads(DATA.read_text(encoding="utf8"))
for name, gain in GAIN.items():
    table[name]["gain"] = gain
for name, vary in VARY.items():
    table[name]["pitch_var"] = max(table[name]["pitch_var"], vary)
# The horn comes from the ship, as the blast does.
table["captain_horn"].update(bus="world", min_dist=8, max_dist=120)
table["flap_storm"].update(min_dist=6, max_dist=70)
table["captain_pulse"].update(min_dist=18, max_dist=160)
for name, row in table.items():
    if len(row["files"]) > 1 and not row["loop"]:
        rms = [loudest(ROOT / "assets/sounds" / f) for f in row["files"]]
        aim = sorted(rms)[len(rms) // 3]
        row["levels"] = [round(min(1.25, max(0.3, aim / r)), 2) for r in rms]
DATA.write_text(json.dumps(table, indent=1) + "\n", encoding="utf8", newline="\n")
print({k: v["levels"] for k, v in table.items() if k.startswith("step_")})
