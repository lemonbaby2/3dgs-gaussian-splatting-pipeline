#!/bin/bash
echo "=========== STATUS ==========="
echo "--- clone log ---"
tail -6 /home/lizp/gs3d/log_clone.txt 2>/dev/null || echo "(none)"
echo "--- gsplat src ---"
ls -d /home/lizp/gs3d/gsplat 2>/dev/null && ls /home/lizp/gs3d/gsplat/examples/ 2>/dev/null | head -8
echo "--- tarball ---"
ls -lh /home/lizp/gs3d/*.tar.gz 2>/dev/null || echo "(none)"
echo "--- data ---"
du -sh /home/lizp/gs3d/data/garden 2>/dev/null
echo -n "images_4 count: "; ls /home/lizp/gs3d/data/garden/images_4 2>/dev/null | wc -l
echo -n "sparse files: "; ls /home/lizp/gs3d/data/garden/sparse/0 2>/dev/null | tr '\n' ' '
echo
echo "--- python env ---"
/home/lizp/gs3d/venv/bin/python -c "import torch;print('torch',torch.__version__,torch.version.cuda)" 2>&1 | tail -2
/home/lizp/gs3d/venv/bin/python -c "import gsplat;print('gsplat',gsplat.__version__)" 2>&1 | tail -1
echo "--- pip procs ---"
ps aux | grep -E "pip|python.*install" | grep -v grep | head -4
echo "--- setup log ---"
tail -8 /home/lizp/gs3d/log_setup.txt 2>/dev/null || echo "(no log file)"
echo "=========== END ==========="
