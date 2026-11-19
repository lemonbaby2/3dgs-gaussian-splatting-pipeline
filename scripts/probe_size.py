import json
import urllib.request

BASE = "https://hf-mirror.com/api/datasets/mileleap/mipnerf360/tree/main"
paths = ["garden/images_4", "garden/images_8", "garden/images_2", "garden/sparse", "garden/sparse/0"]

total = 0
for p in paths:
    try:
        with urllib.request.urlopen(f"{BASE}/{p}", timeout=25) as r:
            d = json.load(r)
    except Exception as e:
        print(f"{p}: ERR {e}")
        continue
    size = sum(x.get("size", 0) for x in d if x.get("type") == "file")
    total += size
    names = [x["path"].split("/")[-1] for x in d if x.get("type") == "file"][:6]
    print(f"{p:22s} files={len(d):4d}  {size/1024/1024:8.1f} MB   e.g. {names}")
print(f"\nTOTAL(before dedup) = {total/1024/1024:.1f} MB")
