#!/bin/bash
# room 室内房间 5 分钟可视化 MP4
# 参数说明: 室内场景沿真实相机轨迹，push_out 小(避免穿墙/贴脸)，min_opacity 过滤浮尘
OUTDIR=/home/lizp/gs3d/results/${1:-room_v2}
PLY=${2:-ckpt_4000.ply}
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/render_video.py" /home/lizp/gs3d/render_video.py
sed -i 's/\r$//' /home/lizp/gs3d/render_video.py
OUT=$OUTDIR/Room_3DGS_3min.mp4
rm -f "$OUT"
python -u /home/lizp/gs3d/render_video.py \
  --result "$OUTDIR" --ply "$PLY" --out "$OUT" \
  --seconds 180 --fps 24 --crf 22 --loops 1.0 \
  --push_out 0.10 --min_opacity 0.10 \
  --radius_scale 2.6 --height_scale 1.4 2>&1 | tail -20
echo "=== 原始成品 ==="
ls -lh "$OUT"
# 压缩 720p
OUT720=$OUTDIR/Room_3DGS_3min_720p.mp4
ffmpeg -y -i "$OUT" -vf scale=1088:704 -c:v libx264 -crf 28 -preset slow \
  -pix_fmt yuv420p -movflags +faststart "$OUT720" 2>&1 | tail -1
echo "=== 720p 成品 ==="
ls -lh "$OUT720"
# 拷贝到 Windows output
cp "$OUT720" "/mnt/d/workbuddy output/三维高斯/output/Room_3DGS_3min_720p.mp4"
echo "=== 已落盘 Windows output ==="
ls -lh "/mnt/d/workbuddy output/三维高斯/output/Room_3DGS_3min_720p.mp4"
