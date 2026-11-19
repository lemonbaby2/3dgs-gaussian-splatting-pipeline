import json
import os
import sys
import urllib.request

REPO = "mileleap/mipnerf360"
BASE_API = f"https://hf-mirror.com/api/datasets/{REPO}/tree/main"
BASE_DL = f"https://hf-mirror.com/datasets/{REPO}/resolve/main"
DEST = "/home/lizp/gs3d/data/garden"

SUBDIRS = ["garden/images_4", "garden/sparse/0"]

# 1. collect file list
files = []
for sd in SUBDIRS:
    with urllib.request.urlopen(f"{BASE_API}/{sd}", timeout=30) as r:
        d = json.load(r)
    for x in d:
        if x.get("type") == "file":
            files.append(x["path"])

print(f"files to download: {len(files)}", flush=True)

# 2. write url list for curl
os.makedirs("/tmp/gdl", exist_ok=True)
with open("/tmp/gdl/urls.txt", "w") as f:
    for p in files:
        tk = p.split("/", 1)[1]          # garden/images_4/x.jpg -> images_4/x.jpg
        rel = tk
        out = os.path.join(DEST, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        f.write(f"{BASE_DL}/{p}\n")
        f.write(f"  output = {out}\n")

print("url list written", flush=True)
