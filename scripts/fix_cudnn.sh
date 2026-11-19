#!/bin/bash
cd /home/lizp/gs3d
source venv/bin/activate
LOG=/home/lizp/gs3d/log_nv2.txt
: > "$LOG"
IDX="https://download.pytorch.org/whl/cu128"

for dep in "nvidia-cudnn-cu12==9.7.1.26" "nvidia-cusparse-cu12==12.5.7.53" "nvidia-cusolver-cu12==11.7.2.55" "nvidia-cufile-cu12==1.13.0.11"; do
  echo "=========== $dep  [$(date +%H:%M:%S)]" | tee -a "$LOG"
  for i in 1 2 3; do
    python -m pip install --progress-bar off --timeout 300 --retries 6 \
      --index-url "$IDX" "$dep" >>"$LOG" 2>&1
    if python -c "import importlib.metadata as m; m.version('$dep'.split('==')[0])" >/dev/null 2>&1; then
      echo "  >>> INSTALLED $dep" | tee -a "$LOG"
      break
    fi
    echo "  >>> retry $i" | tee -a "$LOG"
    sleep 4
  done
done

echo "=== final list ===" | tee -a "$LOG"
python -m pip list 2>/dev/null | grep -i nvidia | tee -a "$LOG"

echo "=== import test ===" | tee -a "$LOG"
python - <<'PY' 2>&1 | tee -a "$LOG"
import torch
print("TORCH_OK", torch.__version__, torch.version.cuda, "avail", torch.cuda.is_available(), "n", torch.cuda.device_count())
for i in range(torch.cuda.device_count()):
    print("  gpu", i, torch.cuda.get_device_name(i), torch.cuda.get_device_capability(i))
x = torch.randn(2048, 2048, device="cuda:1")
print("  matmul cuda:1 ok", float((x @ x).sum()) != 0)
y = torch.randn(1024, 1024, device="cuda:0")
print("  matmul cuda:0 ok", float((y @ y).sum()) != 0)
PY
