"""Write ASSETS.md from the provenance records, and say which shipped files no record covers."""
import json, pathlib
a = json.load(open("assets/provenance.json", encoding="utf8")); s = json.load(open("assets/provenance_sounds.json", encoding="utf8"))
src = [r for r in s if r.get("kind") == "source"]; made = [r for r in s if r.get("kind") != "source"]
row = lambda r: f"| [{r['title']}]({r['url']}) | {r['creator']} | {r['license']} | {'yes' if r.get('credit_required') else 'no'} | {len(r.get('files', []))} |"
head = "| Source | By | Licence | Credit required | Files |\n|---|---|---|---|---|\n"
covered = {f for r in a for f in r.get("files", [])}
named = {f for r in s for f in r.get("files", [])} | {r.get("file") for r in made}
loose = [str(p).replace("\\", "/") for d in ("textures", "fonts", "sounds") for p in sorted(pathlib.Path("assets", d).rglob("*")) if p.is_file()]
loose = [p for p in loose if p not in covered and p.split("/")[-1] not in named and not any(p.startswith(c.rstrip("/") + "/") for c in covered)]
groups = {}
for p in loose: groups.setdefault(p.rsplit("/", 1)[0], []).append(p.rsplit("/", 1)[1])
open("ASSETS.md", "w", encoding="utf8", newline="\n").write(f"""# Assets

Written by `python tools/assets_md.py` from `assets/provenance.json` and `assets/provenance_sounds.json`, which also hold addresses, dates and checksums. Licence texts are in `assets/licenses/`.

## Made for this game
Every model in `assets/models` is built by the Blender scripts in `assets_src/blender` (run through `tools/blend.py`). The people, Jo's arms and the Host's face start from the borrowed base bodies named below; the rest starts from nothing. Rooms come from `assets_src/levels`, the kit's drawings and the labels from scripts in `tools` and `assets_src/textures`. {len(made)} records describe sounds synthesised or mixed by `tools/build_sounds.py`.

## Borrowed pictures, surfaces, bodies and lettering
{head}{chr(10).join(map(row, a))}

## Borrowed recordings
{head}{chr(10).join(map(row, src))}

## Files no record names
{chr(10).join(f'- `{k}`: {len(v)} ({", ".join(v[:4])}{", ..." if len(v) > 4 else ""})' for k, v in groups.items()) or 'None.'}
""")
print({r["license"] for r in a + src}, "uncovered:", {k: len(v) for k, v in groups.items()})
