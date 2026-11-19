#!/bin/bash
cd /home/lizp/gs3d
cp "/mnt/d/workbuddy output/三维高斯/scripts/download_room.py" /home/lizp/gs3d/download_room.py
sed -i 's/\r$//' /home/lizp/gs3d/download_room.py
source venv/bin/activate
python -u download_room.py > /home/lizp/gs3d/log_dl_room.txt 2>&1
echo "=== 下载日志尾部 ==="
tail -5 /home/lizp/gs3d/log_dl_room.txt
echo "=== 校验 ==="
echo -n "images_4 张数: "; ls data/room/images_4/ 2>/dev/null | wc -l
echo -n "sparse/0 文件数: "; ls data/room/sparse/0/ 2>/dev/null | wc -l
du -sh data/room 2>/dev/null
