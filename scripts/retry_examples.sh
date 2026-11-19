#!/bin/bash
RAW="https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.5.3"
DST=/home/lizp/gs3d/gsplat
mkdir -p "$DST/examples/datasets"
echo "=== torch status ==="
/home/lizp/gs3d/venv/bin/python -c "import torch;print('torch OK',torch.__version__)" 2>&1 | tail -1
echo "=== retry fetch (5 attempts each) ==="
for f in examples/simple_trainer.py examples/datasets/colmap.py examples/datasets/traj.py examples/datasets/__init__.py; do
  out="$DST/$f"
  for i in 1 2 3 4 5; do
    code=$(timeout 30 curl -4 -sL --retry 2 -o "$out" -w "%{http_code}" "$RAW/$f" 2>/dev/null)
    sz=$(stat -c%s "$out" 2>/dev/null || echo 0)
    if [ "$code" = "200" ] && [ "$sz" -gt 100 ]; then echo "  OK [$i] $sz $f"; break; fi
    [ "$i" = "5" ] && echo "  FAIL $code/$sz $f"
    sleep 2
  done
done
