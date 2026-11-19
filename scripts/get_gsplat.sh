#!/bin/bash
set -e
cd /home/lizp/gs3d
TAR=gsplat-1.5.3.tar.gz
if [ ! -f "$TAR" ]; then
  echo "downloading tarball via gh-proxy..."
  timeout 300 curl -L -o "$TAR" "https://gh-proxy.com/https://github.com/nerfstudio-project/gsplat/archive/refs/tags/v1.5.3.tar.gz" 2>&1 | tail -2
fi
ls -lh "$TAR"
if [ ! -d gsplat ]; then
  tar xzf "$TAR"
  mv gsplat-1.5.3 gsplat
fi
echo "=== examples ==="
ls gsplat/examples/ | head -20
echo "=== datasets ==="
ls gsplat/examples/datasets/ 2>/dev/null | head
