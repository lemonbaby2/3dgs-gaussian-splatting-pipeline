#!/bin/bash
# 从 raw.githubusercontent 逐个拉取 gsplat examples 所需文件
RAW="https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.5.3"
DST=/home/lizp/gs3d/gsplat
mkdir -p "$DST/examples/datasets"

FILES=(
  "examples/simple_trainer.py"
  "examples/utils.py"
  "examples/datasets/__init__.py"
  "examples/datasets/colmap.py"
  "examples/datasets/traj.py"
  "examples/datasets/normal.py"
  "examples/datasets/nerfstudio.py"
  "examples/datasets/blender.py"
)

ok=0; fail=0
for f in "${FILES[@]}"; do
  out="$DST/$f"
  code=$(timeout 60 curl -sL -o "$out" -w "%{http_code}" "$RAW/$f" 2>/dev/null)
  sz=$(stat -c%s "$out" 2>/dev/null || echo 0)
  if [ "$code" = "200" ] && [ "$sz" -gt 100 ]; then
    echo "  OK   $sz  $f"
    ok=$((ok+1))
  else
    echo "  FAIL $code/$sz  $f"
    fail=$((fail+1))
  fi
done
echo "RESULT ok=$ok fail=$fail"
