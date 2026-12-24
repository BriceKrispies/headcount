"""Fetches the CC0 sound archives named in assets/provenance_sounds.json into downloads/sounds/<source id>/.

Only official pages are used (OpenGameArt pages list the archive links; each page must state CC0).
Every archive must match its pinned SHA-256. A source with no pin yet is pinned on first download
when run with --pin, and the provenance file is rewritten with the hash and the download date.
Only audio members are extracted, with 7z and an include filter; nothing from an archive is run.
Requests send the User-Agent "asset-fetch/1.0" and no personal or project details.
"""
import datetime, hashlib, html, json, os, re, subprocess, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVENANCE = os.path.join(ROOT, "assets", "provenance_sounds.json")
OUT = os.path.join(ROOT, "downloads", "sounds")
AUDIO = ["*.wav", "*.ogg", "*.mp3", "*.flac"]
UA = "asset-fetch/1.0"
FILES_BASE = "https://opengameart.org/sites/default/files/"


def fetch(url, tries=4):
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(request, timeout=300).read()
        except OSError:
            if attempt == tries - 1:
                raise


def check_page(entry):
    text = fetch(entry["url"]).decode("utf8", "replace")
    names = re.findall(r"license-name[^>]*>(.*?)<", text)
    if "CC0" not in names:
        raise SystemExit(f"{entry['id']}: page licence is {names}, not CC0")
    if not entry.get("title") or entry["title"] == entry["id"]:
        found = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if found:
            entry["title"] = html.unescape(re.sub(r"<[^>]+>", "", found.group(1))).strip()
    if entry.get("title") == entry["id"] or not entry.get("title"):
        found = re.search(r"<title>(.*?)</title>", text, re.S)
        if found:
            entry["title"] = html.unescape(found.group(1)).split("|")[0].strip()


def main():
    pin = "--pin" in sys.argv
    rows = json.load(open(PROVENANCE, encoding="utf8"))
    sources = [r for r in rows if r["kind"] == "source"]

    def one(entry):
        check_page(entry)
        home = os.path.join(OUT, entry["id"])
        os.makedirs(home, exist_ok=True)
        for name in entry["archives"]:
            path = os.path.join(home, urllib.parse.unquote(name))
            if not os.path.exists(path):
                data = fetch(FILES_BASE + name)
                open(path, "wb").write(data)
            digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
            known = entry["sha256"].get(name)
            if known is None and pin:
                entry["sha256"][name] = digest
            elif known != digest:
                raise SystemExit(f"{entry['id']} {name}: sha256 {digest}, expected {known}")
            if entry["downloaded"] is None:
                entry["downloaded"] = datetime.date.today().isoformat()
            if path.lower().endswith((".zip", ".7z")):
                subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", "-o" + home, path, "-xr!__MACOSX",
                                *[f"-ir!{p}" for p in AUDIO]], check=True, stdin=subprocess.DEVNULL, timeout=900)
                print("extracted", entry["id"], name, flush=True)
        return entry["id"]

    with ThreadPoolExecutor(4) as pool:
        print("fetched", *pool.map(one, sources))
    if pin or any(r["downloaded"] for r in sources):
        json.dump(rows, open(PROVENANCE, "w", encoding="utf8", newline="\n"), indent=1, ensure_ascii=False)
        open(PROVENANCE, "a", encoding="utf8", newline="\n").write("\n")


main()
