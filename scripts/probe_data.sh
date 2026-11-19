#!/bin/bash
export HF_ENDPOINT=https://hf-mirror.com
for r in "ethanweber/Mip-NeRF_360_Processed_with_Nerfstudio" "nvs-bench/mipnerf360" "mileleap/mipnerf360"; do
  echo "=== $r ==="
  timeout 25 curl -s "https://hf-mirror.com/api/datasets/${r}/tree/main" > /tmp/tree.json 2>&1
  python3 /mnt/d/workbuddy\ output/三维高斯/scripts/parse_tree.py /tmp/tree.json
done
