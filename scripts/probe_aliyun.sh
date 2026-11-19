#!/bin/bash
echo "=== pip cache has torch? ==="
find ~/.cache/pip -iname "*torch*" -size +100M 2>/dev/null | head -5
echo "=== aliyun pytorch-wheels cu128 ==="
timeout 25 curl -s "https://mirrors.aliyun.com/pytorch-wheels/cu128/" 2>&1 | grep -oE 'torch-2\.7\.1[^"<]*cp310[^"<]*linux_x86_64\.whl' | head -5
echo "=== aliyun speed test (100MB range) ==="
timeout 30 curl -s -r 0-104857600 -o /dev/null -w "aliyun: %{size_download}B @ %{speed_download} B/s\n" \
  "https://mirrors.aliyun.com/pytorch-wheels/cu128/torch-2.7.1%2Bcu128-cp310-cp310-linux_x86_64.whl" 2>&1
echo "=== current pip download speed ==="
ls -la /tmp/pip-* 2>/dev/null | head -3
du -sh /home/lizp/whl 2>/dev/null
