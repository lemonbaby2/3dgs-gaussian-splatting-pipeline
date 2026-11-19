#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="8.9;12.0"
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_install2.txt
: > "$LOG"

echo "[$(date +%H:%M:%S)] kill stale pip" | tee -a "$LOG"
pkill -f "pip install --index-url" 2>/dev/null
sleep 2

echo "[$(date +%H:%M:%S)] install torch (cache warm)" | tee -a "$LOG"
python -m pip install --progress-bar off \
  --index-url https://download.pytorch.org/whl/cu128 \
  torch==2.7.1 torchvision==0.22.1 2>&1 | tee -a "$LOG" | grep -E "Downloading|Installing|Successfully|ERROR|error:" | tail -30

echo "[$(date +%H:%M:%S)] verify" | tee -a "$LOG"
python -c "import torch;print('TORCH_OK',torch.__version__,torch.version.cuda,torch.cuda.is_available())" 2>&1 | tee -a "$LOG"
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
