#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
mkdir -p results/test
python -u /home/lizp/gs3d/render_video.py \
  --result /home/lizp/gs3d/results/_probe \
  --out /home/lizp/gs3d/results/test/probe_15s.mp4 \
  --seconds 15 --fps 24 2>&1 | tail -25
echo "EXIT=$?"
ls -lh /home/lizp/gs3d/results/test/
