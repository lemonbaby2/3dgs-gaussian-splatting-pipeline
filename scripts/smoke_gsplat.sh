#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="12.0"
export MAX_JOBS=8
cd /home/lizp/gs3d
source venv/bin/activate

echo "[$(date +%H:%M:%S)] smoke test -> triggers JIT build"
python -u - <<'PY'
import torch, time
print("torch", torch.__version__, "cap1", torch.cuda.get_device_capability(1), flush=True)
import gsplat
from gsplat import rasterization
print("gsplat", gsplat.__version__, flush=True)
N = 1000
dev = "cuda:1"
means = torch.randn(N, 3, device=dev) * 0.5
quats = torch.zeros(N, 4, device=dev); quats[:, 0] = 1.0
scales = torch.log(torch.full((N, 3), 0.02, device=dev))
opac = torch.logit(torch.full((N,), 0.5, device=dev))
cols = torch.zeros(N, 1, 3, device=dev)
vm = torch.eye(4, device=dev)[None].clone(); vm[0, 2, 3] = 2.0
K = torch.tensor([[[300.0, 0, 160], [0, 300.0, 120], [0, 0, 1]]], device=dev)
t0 = time.time()
print("first call (JIT compile)...", flush=True)
rgb, alpha, meta = rasterization(means, quats, scales, opac, cols, vm, K, 320, 240,
                                 sh_degree=0, packed=False)
torch.cuda.synchronize()
print(f"SMOKE OK  compile+run={time.time()-t0:.0f}s  shape={tuple(rgb.shape)} mean={float(rgb.mean()):.4f}", flush=True)
t1 = time.time()
for _ in range(10):
    rgb, alpha, meta = rasterization(means, quats, scales, opac, cols, vm, K, 320, 240, sh_degree=0, packed=False)
torch.cuda.synchronize()
print(f"steady {(time.time()-t1)/10*1000:.1f} ms/frame (1000 splats)", flush=True)
PY
echo "[$(date +%H:%M:%S)] SMOKE_DONE rc=$?"
