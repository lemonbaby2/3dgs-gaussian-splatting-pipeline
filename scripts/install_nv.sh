#!/bin/bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="8.9;12.0"
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_nv.txt
: > "$LOG"

echo "[$(date +%H:%M:%S)] parse pinned deps" | tee -a "$LOG"
python - <<'PY' 2>&1 | tee -a "$LOG"
import glob, zipfile, re
whl = glob.glob('/home/lizp/whl/torch-*.whl')[0]
z = zipfile.ZipFile(whl)
meta = [n for n in z.namelist() if n.endswith('METADATA') and '.dist-info/' in n][0]
txt = z.read(meta).decode()
deps = re.findall(r'^Requires-Dist:\s*([^;\n]+)', txt, re.M)
pinned = [d.strip() for d in deps if d.lower().startswith('nvidia-')]
print("pinned:", pinned)
open('/tmp/nv_pinned.txt', 'w').write('\n'.join(pinned))
PY

echo "[$(date +%H:%M:%S)] install nvidia deps one by one" | tee -a "$LOG"
while read -r dep; do
  [ -z "$dep" ] && continue
  name=$(echo "$dep" | sed 's/[=<>].*//')
  echo "--- $dep" | tee -a "$LOG"
  ok=0
  for i in 1 2 3; do
    if python -m pip install --progress-bar off --timeout 240 --retries 5 \
        --index-url https://download.pytorch.org/whl/cu128 "$dep" 2>&1 \
        | grep -qE "Successfully installed|already satisfied"; then
      echo "    OK (try $i)" | tee -a "$LOG"; ok=1; break
    fi
    echo "    retry $i failed" | tee -a "$LOG"; sleep 3
  done
  [ "$ok" = "0" ] && echo "    FAILED $dep" | tee -a "$LOG"
done < /tmp/nv_pinned.txt

echo "[$(date +%H:%M:%S)] install torch offline" | tee -a "$LOG"
python -m pip install --no-deps --no-index --find-links /home/lizp/whl \
  torch==2.7.1 torchvision==0.22.1 2>&1 | grep -E "Successfully|ERROR" | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] other deps" | tee -a "$LOG"
for p in filelock fsspec jinja2 networkx opt-einsum optree setuptools sympy typing-extensions triton; do
  python -m pip install -q --progress-bar off --timeout 180 --retries 4 \
    --index-url https://download.pytorch.org/whl/cu128 "$p" 2>&1 | grep -E "ERROR" | head -2
done
echo "  other deps done" | tee -a "$LOG"

echo "[$(date +%H:%M:%S)] VERIFY" | tee -a "$LOG"
python -c "import torch;print('TORCH_OK',torch.__version__,torch.version.cuda,'avail',torch.cuda.is_available(),'n',torch.cuda.device_count());[print(' gpu',i,torch.cuda.get_device_name(i),torch.cuda.get_device_capability(i)) for i in range(torch.cuda.device_count())]" 2>&1 | tee -a "$LOG"
echo "[$(date +%H:%M:%S)] DONE" | tee -a "$LOG"
