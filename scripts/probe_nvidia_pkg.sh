#!/bin/bash
echo "=== tuna has nvidia-nvjitlink? ==="
timeout 20 curl -s "https://pypi.tuna.tsinghua.edu.cn/simple/nvidia-nvjitlink-cu12/" | grep -oE 'nvidia_nvjitlink_cu12-12\.8\.61[^"#]*' | head -3
echo "=== aliyun ==="
timeout 20 curl -s "https://mirrors.aliyun.com/pypi/simple/nvidia-nvjitlink-cu12/" | grep -oE 'nvidia_nvjitlink_cu12-12\.8\.61[^"#]*' | head -3
echo "=== direct pypi.nvidia.com (retry 3) ==="
for i in 1 2 3; do
  code=$(timeout 25 curl -sL -o /tmp/nv.whl -w "%{http_code}:%{size_download}" \
    "https://pypi.nvidia.com/nvidia-nvjitlink-cu12/nvidia_nvjitlink_cu12-12.8.61-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl" 2>&1)
  echo "  try$i -> $code"
  sz=$(stat -c%s /tmp/nv.whl 2>/dev/null || echo 0)
  [ "$sz" -gt 1000 ] && { echo "  got $sz bytes"; break; }
done
