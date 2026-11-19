import json, sys
import numpy as np
from scipy.spatial.transform import Rotation as SR
sys.path.insert(0, "/home/lizp/gs3d")
from render_video_smooth import reorder_tsp, reorder_angle

res = sys.argv[1] if len(sys.argv) > 1 else "/home/lizp/gs3d/results/room_v2"
norm = json.load(open(f"{res}/norm.json"))
c2w = np.array(norm["c2w"], np.float64)

def report(tag, c):
    pos = c[:, :3, 3]
    rots = SR.from_matrix(c[:, :3, :3])
    d = np.linalg.norm(np.diff(pos, axis=0), axis=1)
    ang = (rots[:-1].inv() * rots[1:]).magnitude() * 180 / np.pi
    med = np.median(d)
    sp = np.where(d > med * 4)[0]
    print(f"[{tag}] pos med={med:.4f} max={d.max():.4f} | rot med={np.median(ang):.1f} max={ang.max():.1f} | spikes={len(sp)} {sp[:15].tolist()}")

report("original", c2w)
report("angle", reorder_angle(c2w))
c_tsp, order = reorder_tsp(c2w)
report("tsp", c_tsp)

# 找出旋转 outlier：与最近邻旋转角 > 60° 的相机（COLMAP 建错的位姿）
rots = SR.from_matrix(c2w[:, :3, :3])
pos = c2w[:, :3, 3]
N = len(c2w)
rd = np.zeros((N, N), np.float32)
pd = np.linalg.norm(pos[:, None] - pos[None, :], axis=2)
for i in range(N):
    rd[i] = (rots[i].inv() * rots).magnitude() * 180 / np.pi
np.fill_diagonal(rd, 1e9)
nn_rot = rd.min(1)          # 与最近的另一个相机的旋转角
bad = np.where(nn_rot > 40)[0]
print(f"[outlier] 与最近邻旋转>40° 的相机 {len(bad)} 个: {bad.tolist()}")
for i in bad[:20]:
    j = rd[i].argmin()
    print(f"   cam{i}: 最近邻cam{j}, 旋转差={rd[i,j]:.1f}°, 位置差={pd[i,j]:.3f}")

# TSP 路径自身的突跳
c_tsp, _ = reorder_tsp(c2w)
rt = SR.from_matrix(c_tsp[:, :3, :3]); pt = c_tsp[:, :3, 3]
dt = np.linalg.norm(np.diff(pt, axis=0), axis=1)
at = (rt[:-1].inv() * rt[1:]).magnitude() * 180 / np.pi
print(f"[tsp-steps] 旋转>30° 的步数: {(at>30).sum()}, 位置>0.5 的步数: {(dt>0.5).sum()}")
for k in np.where(at > 40)[0][:15]:
    print(f"   step{k}: rot={at[k]:.1f}° pos={dt[k]:.3f}")
