"""诊断相机序列空间连续性：相邻位置距离/旋转角差，检测突跳。"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as SR

res = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/lizp/gs3d/results/room_v2")
norm = json.loads((res / "norm.json").read_text())
c2w = np.array(norm["c2w"], np.float64)
pos = c2w[:, :3, 3]
N = len(pos)

d = np.linalg.norm(np.diff(pos, axis=0), axis=1)          # 相邻位置距离
rots = SR.from_matrix(c2w[:, :3, :3])
ang = (rots[:-1].inv() * rots[1:]).magnitude() * 180 / np.pi  # 相邻旋转角差(度)

print(f"[traj] {N} cams")
print(f"[pos-step] median={np.median(d):.4f} mean={d.mean():.4f} max={d.max():.4f} p90={np.percentile(d,90):.4f}")
print(f"[rot-step] median={np.median(ang):.2f}° mean={ang.mean():.2f}° max={ang.max():.2f}° p90={np.percentile(ang,90):.2f}°")
med = np.median(d)
spikes = np.where(d > med * 4)[0]
print(f"[spike] 位置突跳(>4x中位数) {len(spikes)} 处: {spikes[:20].tolist()}")
if len(spikes):
    for i in spikes[:10]:
        print(f"   cam{i}->cam{i+1}: dist={d[i]:.3f} rot={ang[i]:.1f}°")

# 闭合衔接（末->首）
dclose = np.linalg.norm(pos[0] - pos[-1])
angclose = (rots[-1].inv() * rots[0]).magnitude() * 180 / np.pi
print(f"[close] 末->首 dist={dclose:.4f} rot={angclose:.2f}°  (应接近 median 才平滑)")

# 相机是否绕中心单调（用角度展开检查是否来回跳）
center = pos.mean(0)
v = pos - center
v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
# 用第一个相机的法向做参考轴，投影到平面算角度
axis = np.cross(v[0], v[1]); axis /= np.linalg.norm(axis)
x = np.cross(axis, v[0]); x /= np.linalg.norm(x)
angles = np.degrees(np.arctan2((v @ np.cross(axis, x)), (v @ x)))
da = np.diff(np.unwrap(np.radians(angles))) * 180 / np.pi
print(f"[orbit] 环绕角增量 median={np.median(da):.2f}° 负向步数={(da<0).sum()}/{len(da)} (接近0=单向绕圈)")
