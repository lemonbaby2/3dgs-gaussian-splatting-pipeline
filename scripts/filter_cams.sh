#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/filter_cams.py" /home/lizp/gs3d/filter_cams.py
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/filter_cams.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
python -u /home/lizp/gs3d/filter_cams.py /home/lizp/gs3d/results/room_v2 ckpt_4000.ply 2>&1 | tail -20
