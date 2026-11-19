#!/bin/bash
# torch cu128 从 SJTU 镜像直下（~9.7MB/s），nvidia 依赖走清华源
set -o pipefail
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDA_HOME=/usr/local/cuda-12.8
export TORCH_CUDA_ARCH_LIST="8.9;12.0"
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_torch3.txt
: > "$LOG"
TUNA="https://pypi.tuna.tsinghua.edu.cn/simple"
SJTU="https://mirror.sjtu.edu.cn/pytorch-wheels/cu128"
WHL=/home/lizp/whl
mkdir -p "$WHL"

download() {
  local name="$1"
  if [ -f "$WHL/$name" ] && [ "$(stat -c%s "$WHL/$name")" -gt 1000000 ]; then
    echo "  cached $name"; return 0
  fi
  echo "  downloading $name ..." | tee -a "$LOG"
  for i in 1 2 3; do
    curl -sL --retry 3 -C - -o "$WHL/$name" "$SJTU/$name" 2>/dev/null
    local sz=$(stat -c%s "$WHL/$name" 2>/dev/null || echo 0)
    if [ "$sz" -gt 1000000 ]; then echo "  OK $name  $((sz/1024/1024)) MB" | tee -a "$LOG"; return 0; fi
    sleep 2
  done
  echo "  FAIL $name" | tee -a "$LOG"; return 1
}

echo "[$(date +%H:%M:%S)] step1 download from SJTU" | tee -a "$LOG"
download "torch-2.7.1%2Bcu128-cp310-cp310-manylinux_2_28_x86_64.whl"
download "torchvision-0.22.1%2Bcu128-cp310-cp310-manylinux_2_28_x86_64.whl"
ls -lh "$WHL" | tee -a "$LOG"

# 文件名里的 %2B 还原成 +
for f in "$WHL"/*%2B*; do [ -e "$f" ] && mv "$f" "${f//%2B/+}"; done

echo "[$(date +%H:%M:%S)] step2 parse deps" | tee -a "$LOG"
python - <<'PY' 2>&1 | tee -a "$LOG"
import glob, zipfile, re, sys
whl = glob.glob('/home/lizp/whl/torch-*.whl')
if not whl: print("NO WHEEL"); sys.exit(1)
z = zipfile.ZipFile(whl[0])
meta = [n for n in z.namelist() if n.endswith('METADATA') and '.dist-info/' in n][0]
txt = z.read(meta).decode()
deps = re.findall(r'^Requires-Dist:\s*([A-Za-z0-9_.\-]+)', txt, re.M)
nv = sorted({d for d in deps if d.lower().startswith('nvidia-')})
ot = sorted({d for d in deps if not d.lower().startswith('nvidia-')})
print("NVIDIA:", len(nv), nv)
print("OTHER:", ot)
open('/tmp/nv.txt','w').write('\n'.join(nv))
open('/tmp/ot.txt','w').write('\n'.join(ot))
PY

echo "[$(date +%H:%M:%S)] step3 install nvidia deps (tuna)" | tee -a "$LOG"
xargs -a /tmp/nv.txt -r python -m pip install -i "$TUNA" --progress-bar off 2>&1 \
  | grep -E "Successfully installed|ERROR" | tail -5 | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] step4 install torch offline" | tee -a "$LOG"
python -m pip install --no-deps --no-index --find-links "$WHL" \
  torch==2.7.1 torchvision==0.22.1 2>&1 | grep -E "Successfully installed|ERROR" | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] step5 other deps" | tee -a "$LOG"
xargs -a /tmp/ot.txt -r python -m pip install -i "$TUNA" --progress-bar off 2>&1 \
  | grep -E "Successfully installed|ERROR" | tail -5 | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] verify" | tee -a "$LOG"
python -c "import torch;print('TORCH_OK',torch.__version__,torch.version.cuda,'avail',torch.cuda.is_available(),'n',torch.cuda.device_count());[print(' gpu',i,torch.cuda.get_device_name(i),torch.cuda.get_device_capability(i)) for i in range(torch.cuda.device_count())]" 2>&1 | tee -a "$LOG"
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
