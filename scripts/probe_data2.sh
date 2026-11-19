#!/bin/bash
export HF_ENDPOINT=https://hf-mirror.com
for p in "nvs-bench/mipnerf360/tree/main/garden" "nvs-bench/mipnerf360/tree/main/bicycle" "mileleap/mipnerf360/tree/main/garden"; do
  echo "=== $p ==="
  timeout 25 curl -s "https://hf-mirror.com/api/datasets/${p}" > /tmp/t2.json 2>&1
  python3 /mnt/d/workbuddy\ output/三维高斯/scripts/parse_tree.py /tmp/t2.json
done
