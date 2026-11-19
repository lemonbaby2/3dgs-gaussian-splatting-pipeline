#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="12.0"
export MAX_JOBS=8
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_gsplat.txt
: > "$LOG"
TUNA="https://pypi.tuna.tsinghua.edu.cn/simple"

echo "[$(date +%H:%M:%S)] base deps" | tee -a "$LOG"
python -m pip install -q --progress-bar off -i "$TUNA" --timeout 180 --retries 4 \
  ninja numpy scipy pillow opencv-python-headless imageio imageio-ffmpeg tqdm plyfile rich 2>&1 \
  | grep -E "ERROR" | head -5
echo "  deps done" | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] build gsplat 1.5.3 (arch 12.0)" | tee -a "$LOG"
python -m pip install --no-build-isolation --progress-bar off -i "$TUNA" \
  --timeout 300 --retries 5 gsplat==1.5.3 > /home/lizp/gs3d/log_gsplat_build.txt 2>&1
echo "  rc=$?" | tee -a "$LOG"
tail -20 /home/lizp/gs3d/log_gsplat_build.txt | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] VERIFY" | tee -a "$LOG"
python - <<'PY' 2>&1 | tee -a "$LOG"
import torch
print("torch", torch.__version__, "cap", torch.cuda.get_device_capability(1))
import gsplat
print("gsplat", getattr(gsplat, "__version__", "?"))
from gsplat import rasterization, export_splats
from gsplat.strategy import DefaultStrategy
print("API import OK")
# 冒烟测试：在 5060Ti 上跑一次 rasterization
N = 1000
dev = "cuda:1"
means = torch.randn(N, 3, device=dev) * 0.5
quats = torch.zeros(N, 4, device=dev); quats[:, 0] = 1.0
scales = torch.log(torch.full((N, 3), 0.02, device=dev))
opac = torch.logit(torch.full((N,), 0.5, device=dev))
cols = torch.zeros(N, 1, 3, device=dev)
viewmat = torch.eye(4, device=dev)[None].clone()
viewmat[0, 2, 3] = 2.0
K = torch.tensor([[[300.0, 0, 160], [0, 300.0, 120], [0, 0, 1]]], device=dev)
rgb, alpha, meta = rasterization(means, quats, scales, opac, cols, viewmat, K, 320, 240,
                                 sh_degree=0, packed=False)
print("SMOKE OK", rgb.shape, float(rgb.mean()))
PY
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
