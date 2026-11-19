#!/bin/bash
# P0 修复后最终 5 分钟视频
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
OUT=/home/lizp/gs3d/results/garden_p0/GeoScan_3DGS_5min_P0.mp4
rm -f "$OUT"
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden_p0 \
  --ply ckpt_5000.ply \
  --out "$OUT" \
  --seconds 300 --fps 24 --crf 22 --loops 1.0 --push_out 0.20 --min_opacity 0.12 \
  --radius_scale 2.6 --height_scale 1.4 2>&1 | tail -30
ls -lh "$OUT"
# 压缩到 720p
ffmpeg -y -i "$OUT" -vf scale=1088:704 -c:v libx264 -crf 28 -preset slow -pix_fmt yuv420p -movflags +faststart \
  /home/lizp/gs3d/results/garden_p0/GeoScan_3DGS_5min_P0_720p.mp4 2>&1 | tail -1
ls -lh /home/lizp/gs3d/results/garden_p0/GeoScan_3DGS_5min_P0_720p.mp4
