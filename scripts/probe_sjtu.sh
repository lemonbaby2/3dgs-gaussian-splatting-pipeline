#!/bin/bash
pkill -f "pip download torch" 2>/dev/null
echo "=== SJTU pytorch-wheels cu128 ==="
timeout 25 curl -sL "https://mirror.sjtu.edu.cn/pytorch-wheels/cu128/" 2>&1 | grep -oE 'torch-2\.7\.1[^"<]*cp310[^"<]*linux_x86_64\.whl' | head -3
echo "--- speed SJTU ---"
timeout 25 curl -sL -r 0-52428800 -o /dev/null -w "sjtu: %{size_download}B @ %{speed_download} B/s code=%{http_code}\n" \
  "https://mirror.sjtu.edu.cn/pytorch-wheels/cu128/torch-2.7.1%2Bcu128-cp310-cp310-manylinux_2_28_x86_64.whl" 2>&1
echo "=== NJU mirror ==="
timeout 20 curl -sL "https://mirror.nju.edu.cn/pytorch-wheels/cu128/" 2>&1 | grep -oE 'torch-2\.7\.1[^"<]*cp310[^"<]*whl' | head -3
echo "=== speed NJU ==="
timeout 25 curl -sL -r 0-52428800 -o /dev/null -w "nju: %{size_download}B @ %{speed_download} B/s code=%{http_code}\n" \
  "https://mirror.nju.edu.cn/pytorch-wheels/cu128/torch-2.7.1%2Bcu128-cp310-cp310-manylinux_2_28_x86_64.whl" 2>&1
