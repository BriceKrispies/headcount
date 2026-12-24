"""The licence texts of every library linked into the game."""
import json, pathlib, re, subprocess


def libraries(platform, program):
    """The text to ship, how many libraries it covers, and those that ship no licence file of their own."""
    cmd = ["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform", platform]
    meta = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf8").stdout)
    packages = {p["id"]: p for p in meta["packages"]}
    nodes = {n["id"]: n for n in meta["resolve"]["nodes"]}
    seen, todo = set(), [p["id"] for p in meta["packages"] if p["name"] == "headcount"]
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += [d["pkg"] for d in nodes[i]["deps"] if any(k["kind"] is None for k in d["dep_kinds"])]
    parts, bare, apache, line = [], [], "", "=" * 78
    read = lambda f: f.read_text(encoding="utf8", errors="replace")
    for p in sorted((packages[i] for i in seen if packages[i]["source"]), key=lambda p: (p["name"], p["version"])):
        d = pathlib.Path(p["manifest_path"]).parent
        texts = sorted(f for f in d.iterdir() if f.is_file() and re.match(r"(?i)(licen[sc]e|copying|notice|unlicense)", f.name))
        apache = apache or next((t for t in (read(f) for f in texts if "APACHE" in f.name.upper()) if "TERMS AND CONDITIONS" in t), "")
        if not texts:
            bare.append(f"{p['name']} {p['version']}: {p['license']}")
        source = p["repository"] or "https://crates.io/crates/" + p["name"]
        parts.append(f"{line}\n{p['name']} {p['version']}\nLicence: {p['license'] or p['license_file']}\nSource: {source}\n{line}\n"
                     + "\n\n".join(f"--- {f.name}\n{read(f).strip()}" for f in texts))
    text = (f"Libraries linked into {program}, and their licences.\n\n" + "\n\n".join(parts)
            + f"\n\n{line}\nApache License 2.0, for the libraries above that ship no text of their own\n{line}\n{apache}\n")
    return text, len(parts), bare
