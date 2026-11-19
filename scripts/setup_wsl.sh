#!/bin/bash
# GeoScan 3DGS 复现 - WSL2 环境安装
set -e
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="8.9;12.0"

ROOT=/home/lizp/gs3d
mkdir -p "$ROOT"
cd "$ROOT"

echo "=== [1/5] venv ==="
if [ ! -d venv ]; then python3 -m venv venv; fi
source venv/bin/activate
python -m pip install -q --upgrade pip setuptools wheel

echo "=== [2/5] torch cu128 (sm_120 support) ==="
if ! python -c "import torch" 2>/dev/null; then
  python -m pip install --index-url https://download.pytorch.org/whl/cu128 \
    torch==2.7.1 torchvision==0.22.1
else
  echo "torch present: $(python -c 'import torch;print(torch.__version__)')"
fi

echo "=== [3/5] deps ==="
python -m pip install -q -i https://pypi.tuna.tsinghua.edu.cn/simple \
  numpy pillow opencv-python-headless imageio imageio-ffmpeg tqdm \
  plyfile rich scipy matplotlib huggingface_hub

echo "=== [4/5] gsplat (build from source, sm_120) ==="
python -m pip install --no-build-isolation gsplat==1.5.3

echo "=== [5/5] verify ==="
python - <<'PY'
import torch, gsplat
print("torch:", torch.__version__, "cuda:", torch.version.cuda, "avail:", torch.cuda.is_available())
for i in range(torch.cuda.device_count()):
    print("  gpu", i, torch.cuda.get_device_name(i), torch.cuda.get_device_capability(i))
print("gsplat:", gsplat.__version__)
x = torch.randn(1024, 1024, device="cuda:1", dtype=torch.float32)
print("matmul on cuda:1 ok:", (x @ x).sum().item() != 0)
PY
echo "=== DONE ==="
