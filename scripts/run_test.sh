#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
mkdir -p results
cp "/mnt/d/workbuddy output/三维高斯/scripts/train_garden.py" /home/lizp/gs3d/train_garden.py
sed -i 's/\r$//' /home/lizp/gs3d/train_garden.py
echo "=========== QUICK TEST 100 steps ==========="
python -u /home/lizp/gs3d/train_garden.py \
  --data_dir /home/lizp/gs3d/data/garden \
  --images images_4 \
  --out /home/lizp/gs3d/results/_test \
  --steps 100 --save_every 100 2>&1 | tail -40
