#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/eval_room.py" /home/lizp/gs3d/eval_room.py
sed -i 's/\r$//' /home/lizp/gs3d/eval_room.py
python -u /home/lizp/gs3d/eval_room.py "${1:-/home/lizp/gs3d/results/room}" 2>&1 | tee /home/lizp/gs3d/log_eval_room_v2.txt | tail -30
