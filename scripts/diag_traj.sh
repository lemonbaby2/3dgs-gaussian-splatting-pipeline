#!/bin/bash
cd /home/lizp/gs3d
source venv/bin/activate
cp "/mnt/d/workbuddy output/三维高斯/scripts/diag_traj.py" /home/lizp/gs3d/diag_traj.py
sed -i 's/\r$//' /home/lizp/gs3d/diag_traj.py
echo "=== room_v2 ==="
python /home/lizp/gs3d/diag_traj.py /home/lizp/gs3d/results/room_v2
echo ""
echo "=== garden_p0 (户外,对照) ==="
python /home/lizp/gs3d/diag_traj.py /home/lizp/gs3d/results/garden_p0
