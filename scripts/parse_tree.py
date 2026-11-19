import json, sys

path = sys.argv[1]
try:
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
except Exception as e:
    print("  parse error:", e)
    print("  raw head:", open(path, "r", encoding="utf-8", errors="replace").read()[:200])
    sys.exit(0)

if isinstance(d, dict):
    print("  dict keys:", list(d.keys())[:8])
    sys.exit(0)

for x in d[:20]:
    t = x.get("type", "?")
    p = x.get("path", "?")
    s = x.get("size", 0)
    mb = s / 1024 / 1024 if isinstance(s, int) else 0
    print(f"  {t:5s} {p:45s} {mb:9.1f} MB")
