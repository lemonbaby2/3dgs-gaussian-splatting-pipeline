#!/bin/bash
# room v2: 关闭 opacity reset (reset_every=100000)，提前停止加密 (refine_stop_iter=3000)
# 根因: v1 在 step3000 reset 后 PSNR 从 30.89 暴跌到 5.02，之后一路衰减
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/train_garden.py" /home/lizp/gs3d/train_room_v2.py
sed -i 's/\r$//' /home/lizp/gs3d/train_room_v2.py
sed -i 's/refine_stop_iter=15000/refine_stop_iter=3000/' /home/lizp/gs3d/train_room_v2.py
sed -i 's/reset_every=3000/reset_every=100000/' /home/lizp/gs3d/train_room_v2.py
echo "=== 确认修改 ==="
grep -n 'refine_stop_iter\|reset_every' /home/lizp/gs3d/train_room_v2.py
LOG=/home/lizp/gs3d/log_train_room_v2.txt
: > "$LOG"
python -u /home/lizp/gs3d/train_room_v2.py \
  --data_dir /home/lizp/gs3d/data/room \
  --images images_4 \
  --out /home/lizp/gs3d/results/room_v2 \
  --steps 4000 --log_every 500 --save_every 1000 \
  --random_bkgd 0.5 --sh_interval 1000 --device cuda:1 >> "$LOG" 2>&1
echo "EXIT=$?" >> "$LOG"
echo "=== 训练日志尾部 ==="
tail -12 "$LOG"
