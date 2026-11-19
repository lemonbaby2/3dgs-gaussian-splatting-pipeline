#!/bin/bash
pkill -f "pip install -i https" 2>/dev/null
pkill -f "xargs -a /tmp/nv.txt" 2>/dev/null
sleep 1

PKG="nvidia_cudnn_cu12-9.7.1.26-py3-none-manylinux_2_27_x86_64.whl"
echo "=== resolve urls ==="
for M in "https://pypi.tuna.tsinghua.edu.cn/simple" "https://mirrors.aliyun.com/pypi/simple" "https://mirrors.cloud.tencent.com/pypi/simple"; do
  url=$(timeout 20 curl -s "$M/nvidia-cudnn-cu12/" 2>/dev/null | grep -oE "https?://[^\"#]*${PKG}[^\"#]*" | head -1)
  echo "$M -> ${url:0:110}"
done

echo "=== speed test 20MB each ==="
test_speed() {
  local label="$1"; local url="$2"
  [ -z "$url" ] && { echo "  $label: no url"; return; }
  timeout 25 curl -sL -r 0-20971520 -o /dev/null -w "  $label: %{size_download}B @ %{speed_download} B/s\n" "$url" 2>&1
}
u1=$(timeout 20 curl -s "https://pypi.tuna.tsinghua.edu.cn/simple/nvidia-cudnn-cu12/" | grep -oE "https?://[^\"#]*${PKG}[^\"#]*" | head -1)
u2=$(timeout 20 curl -s "https://mirrors.aliyun.com/pypi/simple/nvidia-cudnn-cu12/" | grep -oE "https?://[^\"#]*${PKG}[^\"#]*" | head -1)
u3="https://pypi.nvidia.com/nvidia-cudnn-cu12/${PKG}"
test_speed "tuna " "$u1"
test_speed "aliyun" "$u2"
test_speed "nvidia" "$u3"
