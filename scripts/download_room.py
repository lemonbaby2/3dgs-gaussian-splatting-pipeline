import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = "alexmkwizu/gaussian_training_datasets"
BASE_API = f"https://hf-mirror.com/api/datasets/{REPO}/tree/main"
BASE_DL = f"https://hf-mirror.com/datasets/{REPO}/resolve/main"
DEST = "/home/lizp/gs3d/data/room"
SUBDIRS = ["mipnerf360/room/images_4", "mipnerf360/room/sparse/0"]

files = []
for sd in SUBDIRS:
    with urllib.request.urlopen(f"{BASE_API}/{sd}?limit=1000", timeout=40) as r:
        d = json.load(r)
    files += [x["path"] for x in d if x.get("type") == "file"]

print(f"files: {len(files)}", flush=True)
done = [0]
total_bytes = [0]


def fetch(p):
    # p like mipnerf360/room/images_4/DSCF4667.JPG -> images_4/DSCF4667.JPG
    rel = p.split("/", 2)[2]
    out = os.path.join(DEST, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        done[0] += 1
        return 0
    url = f"{BASE_DL}/{p}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=90) as r, open(out, "wb") as f:
                f.write(r.read())
            n = os.path.getsize(out)
            done[0] += 1
            total_bytes[0] += n
            if done[0] % 20 == 0:
                print(f"  {done[0]}/{len(files)}  {total_bytes[0]/1024/1024:.1f} MB", flush=True)
            return n
        except Exception as e:
            if attempt == 2:
                print(f"  FAIL {p}: {e}", flush=True)
                return 0
    return 0


with ThreadPoolExecutor(max_workers=10) as ex:
    futs = [ex.submit(fetch, p) for p in files]
    for _ in as_completed(futs):
        pass

print(f"DOWNLOAD DONE  {done[0]}/{len(files)}  {total_bytes[0]/1024/1024:.1f} MB", flush=True)
