#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
# 测试更大的环绕半径和高度
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden_p0 \
  --ply ckpt_5000.ply \
  --out /home/lizp/gs3d/results/garden_p0/tune.mp4 \
  --seconds 12 --fps 24 --crf 20 --loops 1.0 --push_out 0.20 --min_opacity 0.12 \
  --radius_scale 2.6 --height_scale 1.4 2>&1 | tail -14
cd /home/lizp/gs3d/results/garden_p0 && rm -f tune_*.png
ffmpeg -y -i tune.mp4 -vf "select=eq(n\,0)+eq(n\,80)+eq(n\,160)+eq(n\,240)" -vsync 0 tune_%d.png 2>&1 | tail -1
cp tune_*.png '/mnt/d/workbuddy output/三维高斯/output/' 2>/dev/null
ls -lh tune_*.png
