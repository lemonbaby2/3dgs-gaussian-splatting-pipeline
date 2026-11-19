#!/bin/bash
# room 室内房间场景 3DGS 训练（P0 修复参数，save_every 加密便于择优）
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/train_garden.py" /home/lizp/gs3d/train_garden.py
sed -i 's/\r$//' /home/lizp/gs3d/train_garden.py
LOG=/home/lizp/gs3d/log_train_room.txt
: > "$LOG"
python -u /home/lizp/gs3d/train_garden.py \
  --data_dir /home/lizp/gs3d/data/room \
  --images images_4 \
  --out /home/lizp/gs3d/results/room \
  --steps 6000 --log_every 500 --save_every 1000 \
  --random_bkgd 0.5 --sh_interval 1000 --device cuda:1 >> "$LOG" 2>&1
echo "EXIT=$?" >> "$LOG"
echo "=== 训练日志尾部 ==="
tail -20 "$LOG"
echo "=== ckpt ==="
ls -lh /home/lizp/gs3d/results/room/*.ply 2>/dev/null
