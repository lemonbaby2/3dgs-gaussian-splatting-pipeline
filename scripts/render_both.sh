#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video_smooth.py" /home/lizp/gs3d/render_video_smooth.py
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video_smooth.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py

# ---------- 1) 室内房间 room_v2: TSP 重排 + 严格贴轨迹（连续版） ----------
echo "===== ROOM (TSP 连续版) ====="
ROOM_OUT=/home/lizp/gs3d/results/room_v2/Room_3DGS_3min_smooth.mp4
rm -f "$ROOM_OUT"
python -u /home/lizp/gs3d/render_video_smooth.py \
  --result /home/lizp/gs3d/results/room_v2 --ply ckpt_4000.ply \
  --out "$ROOM_OUT" --seconds 180 --fps 24 --crf 22 --loops 1.0 \
  --reorder tsp --push_out 0.0 --min_opacity 0.10 2>&1 | tail -12
ffmpeg -y -i "$ROOM_OUT" -vf scale=1088:704 -c:v libx264 -crf 28 -preset slow \
  -pix_fmt yuv420p -movflags +faststart \
  /home/lizp/gs3d/results/room_v2/Room_3DGS_3min_smooth_720p.mp4 2>&1 | tail -1
cp /home/lizp/gs3d/results/room_v2/Room_3DGS_3min_smooth_720p.mp4 \
  "/mnt/d/workbuddy output/三维高斯/output/Room_3DGS_3min_smooth_720p.mp4"
echo "ROOM done:"; ls -lh "/mnt/d/workbuddy output/三维高斯/output/Room_3DGS_3min_smooth_720p.mp4"

# ---------- 2) 户外 garden: 原顺序已完美单向绕圈，直接贴真实轨迹 ----------
echo "===== GARDEN (户外) ====="
GD_OUT=/home/lizp/gs3d/results/garden_p0/Garden_3DGS_3min.mp4
rm -f "$GD_OUT"
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden_p0 --ply ckpt_5000.ply \
  --out "$GD_OUT" --seconds 180 --fps 24 --crf 22 --loops 1.0 \
  --push_out 0.06 --min_opacity 0.12 \
  --radius_scale 2.6 --height_scale 1.4 2>&1 | tail -12
ffmpeg -y -i "$GD_OUT" -vf scale=1088:704 -c:v libx264 -crf 28 -preset slow \
  -pix_fmt yuv420p -movflags +faststart \
  /home/lizp/gs3d/results/garden_p0/Garden_3DGS_3min_720p.mp4 2>&1 | tail -1
cp /home/lizp/gs3d/results/garden_p0/Garden_3DGS_3min_720p.mp4 \
  "/mnt/d/workbuddy output/三维高斯/output/Garden_3DGS_3min_720p.mp4"
echo "GARDEN done:"; ls -lh "/mnt/d/workbuddy output/三维高斯/output/Garden_3DGS_3min_720p.mp4"
