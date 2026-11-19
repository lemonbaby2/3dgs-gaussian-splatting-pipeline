#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_still.py" /home/lizp/gs3d/render_still.py
sed -i 's/\r$//' /home/lizp/gs3d/render_still.py
python -u /home/lizp/gs3d/render_still.py "${1:-ckpt_2000.ply}" 2>&1 | tail -10
