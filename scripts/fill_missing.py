import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = "mileleap/mipnerf360"
BASE_API = f"https://hf-mirror.com/api/datasets/{REPO}/tree/main"
BASE_DL = f"https://hf-mirror.com/datasets/{REPO}/resolve/main"
DEST = "/home/lizp/gs3d/data/garden/images_4"

with urllib.request.urlopen(f"{BASE_API}/garden/images_4", timeout=30) as r:
    remote = [x["path"] for x in json.load(r) if x.get("type") == "file"]

local = set(os.listdir(DEST)) if os.path.isdir(DEST) else set()
missing = [p for p in remote if p.split("/")[-1] not in local]
print(f"remote={len(remote)} local={len(local)} missing={len(missing)}")


def fetch(p):
    name = p.split("/")[-1]
    out = os.path.join(DEST, name)
    for _ in range(4):
        try:
            with urllib.request.urlopen(f"{BASE_DL}/{p}", timeout=90) as r:
                data = r.read()
            if len(data) > 1000:
                with open(out, "wb") as f:
                    f.write(data)
                return name, len(data)
        except Exception:
            pass
    return name, 0


if missing:
    with ThreadPoolExecutor(max_workers=6) as ex:
        for name, n in ex.map(fetch, missing):
            print(f"  {name}: {n} bytes")

print("final count:", len(os.listdir(DEST)))
