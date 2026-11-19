#!/bin/bash
# 分步安装 torch：wheel 从 pytorch 官方源，nvidia 依赖走清华镜像
export PATH=/usr/local/cuda-12.8/bin:$PATH
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_torch2.txt
: > "$LOG"
TUNA="https://pypi.tuna.tsinghua.edu.cn/simple"

echo "[$(date +%H:%M:%S)] step1: download torch wheels (no deps)" | tee -a "$LOG"
mkdir -p /home/lizp/whl
python -m pip download torch==2.7.1 torchvision==0.22.1 --no-deps \
  --index-url https://download.pytorch.org/whl/cu128 \
  -d /home/lizp/whl --progress-bar off 2>&1 | grep -E "Saved|Downloading|ERROR" | tee -a "$LOG"
ls -lh /home/lizp/whl/ | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] step2: extract nvidia deps from metadata" | tee -a "$LOG"
python - "$TUNA" <<'PY' 2>&1 | tee -a "$LOG"
import glob, sys, zipfile, re, subprocess
whl = [w for w in glob.glob('/home/lizp/whl/torch-*.whl')]
if not whl:
    print("NO TORCH WHEEL"); sys.exit(1)
z = zipfile.ZipFile(whl[0])
meta = [n for n in z.namelist() if n.endswith('METADATA') and '.dist-info/' in n][0]
txt = z.read(meta).decode()
deps = re.findall(r'^Requires-Dist:\s*([A-Za-z0-9_.\-]+)', txt, re.M)
nv = sorted({d for d in deps if d.lower().startswith('nvidia-')})
other = sorted({d for d in deps if not d.lower().startswith('nvidia-')})
print("NVIDIA_DEPS:", nv)
print("OTHER_DEPS:", other)
open('/tmp/nv_deps.txt','w').write('\n'.join(nv))
open('/tmp/other_deps.txt','w').write('\n'.join(other))
PY

echo "[$(date +%H:%M:%S)] step3: install nvidia deps from tuna" | tee -a "$LOG"
if [ -s /tmp/nv_deps.txt ]; then
  xargs -a /tmp/nv_deps.txt -r python -m pip install -i "$TUNA" --progress-bar off 2>&1 \
    | grep -E "Successfully|ERROR|already satisfied" | tail -20 | tee -a "$LOG"
fi

echo "[$(date +%H:%M:%S)] step4: install torch wheel offline" | tee -a "$LOG"
python -m pip install --no-deps --no-index --find-links /home/lizp/whl \
  torch==2.7.1 torchvision==0.22.1 2>&1 | grep -E "Successfully|ERROR" | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] step5: other deps" | tee -a "$LOG"
if [ -s /tmp/other_deps.txt ]; then
  xargs -a /tmp/other_deps.txt -r python -m pip install -i "$TUNA" --progress-bar off 2>&1 \
    | grep -E "Successfully|ERROR" | tail -5 | tee -a "$LOG"
fi

echo "[$(date +%H:%M:%S)] verify" | tee -a "$LOG"
python -c "import torch;print('TORCH_OK',torch.__version__,torch.version.cuda,'avail',torch.cuda.is_available(),'n',torch.cuda.device_count())" 2>&1 | tee -a "$LOG"
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
