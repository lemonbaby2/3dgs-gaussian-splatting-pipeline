#!/bin/bash
pkill -f train_garden.py 2>/dev/null
sleep 2
export PATH=/usr/local/cuda-12.8/bin:$PATH
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/train_garden.py" /home/lizp/gs3d/train_garden.py
sed -i 's/\r$//' /home/lizp/gs3d/train_garden.py
LOG=/home/lizp/gs3d/log_train.txt
: > "$LOG"
python -u /home/lizp/gs3d/train_garden.py \
  --data_dir /home/lizp/gs3d/data/garden \
  --images images_4 \
  --out /home/lizp/gs3d/results/_probe \
  --steps 3000 --log_every 200 --save_every 3000 >> "$LOG" 2>&1
echo "EXIT=$?" >> "$LOG"
