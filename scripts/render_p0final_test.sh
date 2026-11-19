#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/garden_p0 \
  --ply ckpt_5000.ply \
  --out /home/lizp/gs3d/results/garden_p0/p0final_test.mp4 \
  --seconds 20 --fps 24 --crf 20 --loops 1.0 --push_out 0.20 --min_opacity 0.12 2>&1 | tail -16
cd /home/lizp/gs3d/results/garden_p0 && rm -f pf_*.png
ffmpeg -y -i p0final_test.mp4 -vf "select=eq(n\,0)+eq(n\,120)+eq(n\,240)+eq(n\,360)" -vsync 0 pf_%d.png 2>&1 | tail -1
cp pf_*.png '/mnt/d/workbuddy output/三维高斯/output/' 2>/dev/null
ls -lh pf_*.png
