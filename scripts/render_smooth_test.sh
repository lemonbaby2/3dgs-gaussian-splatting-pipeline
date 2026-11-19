#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video_smooth.py" /home/lizp/gs3d/render_video_smooth.py
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video_smooth.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
# 30秒测试：好相机norm + 剔旋转突跳 + lerp + 无外推
python -u /home/lizp/gs3d/render_video_smooth.py \
  --result /home/lizp/gs3d/results/room_v2 --ply ckpt_4000.ply \
  --norm norm_good.json \
  --out /home/lizp/gs3d/results/room_v2/smooth_test.mp4 \
  --seconds 30 --fps 24 --reorder smooth --pos_interp catmull \
  --push_out 0.10 --min_opacity 0.10 --min_std 0.0 2>&1 | tail -15
