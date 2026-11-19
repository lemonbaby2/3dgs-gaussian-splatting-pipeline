#!/bin/bash
SP=/home/lizp/gs3d/venv/lib/python3.10/site-packages
echo "=== top-level pkgs ==="
ls "$SP" | grep -E "nvidia|^torch" | head -25
echo "=== nvidia/cudnn ==="
ls "$SP/nvidia" 2>/dev/null | head -20
echo "=== libcudnn files ==="
find "$SP/nvidia" -name "libcudnn*" 2>/dev/null | head -8
echo "=== torch dist-info ==="
ls -d "$SP"/torch-*.dist-info 2>/dev/null
echo "=== disk ==="
df -h / | tail -1
echo "=== pip check ==="
/home/lizp/gs3d/venv/bin/python -m pip list 2>/dev/null | grep -iE "torch|nvidia-cudnn|nvidia-cublas|triton"
