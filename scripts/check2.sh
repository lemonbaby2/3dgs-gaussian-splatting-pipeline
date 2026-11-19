#!/bin/bash
cd /home/lizp/gs3d
if [ ! -d gsplat ]; then
  tar xzf gsplat-1.5.3.tar.gz && mv gsplat-1.5.3 gsplat
fi
echo "=== examples ==="
ls gsplat/examples/ | head -20
echo "=== pip cache size ==="
du -sh ~/.cache/pip 2>/dev/null
echo "=== pip tmp ==="
du -sh /tmp/pip-* 2>/dev/null | tail -3
echo "=== images check ==="
echo -n "images_4: "; ls data/garden/images_4 | wc -l
echo -n "size: "; du -sh data/garden/images_4 | cut -f1
echo "=== net speed to pytorch ==="
timeout 12 curl -s -o /dev/null -w "pytorch.org %{speed_download} B/s\n" --max-time 10 https://download.pytorch.org/whl/cu128/torch/ 2>&1
