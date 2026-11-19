#!/bin/bash
# gsplat + 训练/渲染依赖
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="8.9;12.0"
export MAX_JOBS=6
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_gsplat.txt
: > "$LOG"
TUNA="https://pypi.tuna.tsinghua.edu.cn/simple"

echo "[$(date +%H:%M:%S)] check torch" | tee -a "$LOG"
python -c "import torch;print(torch.__version__,torch.version.cuda,torch.cuda.is_available())" 2>&1 | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] base deps" | tee -a "$LOG"
python -m pip install -q -i "$TUNA" --progress-bar off \
  numpy scipy pillow opencv-python-headless imageio imageio-ffmpeg tqdm plyfile rich \
  tyro viser 2>&1 | grep -E "ERROR|Successfully" | tail -3 | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] build gsplat from local src" | tee -a "$LOG"
cd /home/lizp/gs3d/gsplat
python -m pip install --no-build-isolation -i "$TUNA" --progress-bar off . 2>&1 \
  | grep -E "Successfully|ERROR|error:|Building|Compiling" | tail -25 | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] verify gsplat" | tee -a "$LOG"
cd /home/lizp/gs3d
python - <<'PY' 2>&1 | tee -a "$LOG"
import torch
print("torch", torch.__version__, "cuda", torch.version.cuda)
for i in range(torch.cuda.device_count()):
    print(" gpu", i, torch.cuda.get_device_name(i), torch.cuda.get_device_capability(i))
try:
    import gsplat
    print("gsplat", getattr(gsplat, "__version__", "?"))
    from gsplat import rasterization, export_splats
    from gsplat.strategy import DefaultStrategy
    print("API OK: rasterization, export_splats, DefaultStrategy")
except Exception as e:
    print("GSPLAT FAIL:", type(e).__name__, e)
PY
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
