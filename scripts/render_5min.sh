#!/bin/bash
# 最终渲染：5 分钟视频
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py

SEC=${1:-300}
FPS=${2:-24}
PLY=${3:-ckpt_6000.ply}
OUT=${4:-GeoScan_3DGS_5min.mp4}
MINOP=${5:-0.12}

rm -f "/home/lizp/gs3d/results/garden/$OUT"
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden \
  --ply "$PLY" \
  --out "/home/lizp/gs3d/results/garden/$OUT" \
  --seconds "$SEC" --fps "$FPS" --crf 23 --loops 1.0 \
  --push_out 0.20 --min_opacity "$MINOP" 2>&1 | tail -30
ls -lh "/home/lizp/gs3d/results/garden/$OUT"
