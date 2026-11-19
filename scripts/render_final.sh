#!/bin/bash
# 渲染最终视频
# 用法: bash render_final.sh [seconds] [fps] [outname]
set -e
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py

SEC=${1:-300}
FPS=${2:-30}
OUT=${3:-garden_5min.mp4}

python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden \
  --out "/home/lizp/gs3d/results/garden/$OUT" \
  --seconds "$SEC" --fps "$FPS" --crf 22 --loops 2.2 \
  --height_base 0.45 --height_amp 0.22 --radius_amp 0.18 2>&1 | tail -25
echo "EXIT=$?"
ls -lh "/home/lizp/gs3d/results/garden/$OUT"
