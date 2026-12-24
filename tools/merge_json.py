"""Settle a merge conflict in assets/data/{notes,recordings}.json: keep the entries of both sides."""
import json, subprocess, sys
for f in sys.argv[1:]:
    a, b = (json.loads(subprocess.run(["git", "show", f":{n}:{f}"], capture_output=True, check=True).stdout.decode("utf8")) for n in (2, 3))
    for k, v in b.items():
        if isinstance(v, dict) and k in a and not {"title", "who"} & set(v):
            a[k] = {**a[k], **v}
        else:
            a.setdefault(k, v)
    open(f, "w", encoding="utf8", newline="\n").write(json.dumps(a, indent=2, ensure_ascii=False) + "\n")
