#!/bin/bash
set -e
cd /home/lizp/gs3d
echo "=== test github ==="
timeout 20 curl -s -o /dev/null -w "github: %{http_code} %{time_total}s\n" https://github.com || echo "github fail"

if [ ! -d gsplat ]; then
  echo "=== clone gsplat v1.5.3 ==="
  timeout 300 git clone --depth 1 --branch v1.5.3 https://github.com/nerfstudio-project/gsplat.git 2>&1 | tail -5
fi

echo "=== tree ==="
ls -la gsplat/examples/ 2>/dev/null | head -15
