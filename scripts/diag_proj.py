"""验证投影几何：点云是否落在相机视锥内"""
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, "/home/lizp/gs3d")
from render_video import load_ply

res = Path("/home/lizp/gs3d/results/_probe")
norm = json.loads((res / "norm.json").read_text())
W, H = norm["W"], norm["H"]
c2w = np.array(norm["c2w"])
K = np.array(norm["K"][0])
dev = "cuda:1"

splats, deg = load_ply(res / "splat.ply", dev)
means = splats["means"].cpu().numpy()
print(f"n={len(means)}  means center={means.mean(0).round(3)}  "
      f"p5={np.percentile(means,5,axis=0).round(3)}  p95={np.percentile(means,95,axis=0).round(3)}")
print(f"cam0 world pos={c2w[0][:3,3].round(3)}  cam_all_center={c2w[:,:3,3].mean(0).round(3)}")
print(f"dist cam0->mean(means) = {np.linalg.norm(c2w[0][:3,3]-means.mean(0)):.3f}")

for idx in [0, 40, 90]:
    c = c2w[idx]
    w2c = np.linalg.inv(c)
    R, t = w2c[:3, :3], w2c[:3, 3]
    Xc = (R @ means.T).T + t                 # 相机坐标系
    z = Xc[:, 2]
    front = z > 0.01
    # 投影
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    u = fx * Xc[front, 0] / z[front] + cx
    v = fy * Xc[front, 1] / z[front] + cy
    inside = (u >= 0) & (u < W) & (v >= 0) & (v < H)
    print(f"cam{idx}: front={front.sum():6d}/{len(means)}  in_image={inside.sum():6d}  "
          f"z_median(front)={np.median(z[front]) if front.any() else -1:.3f}")
    if front.any():
        print(f"        u range [{u.min():.0f},{u.max():.0f}]  v range [{v.min():.0f},{v.max():.0f}]  (img {W}x{H})")

# 再看相机朝向：c2w 的 -z 应该是视线方向
for idx in [0, 40]:
    c = c2w[idx]
    fwd = -c[:3, 2]
    to_c = c2w[:, :3, 3].mean(0) - c[:3, 3]
    print(f"cam{idx} forward={fwd.round(3)}  to_scene_center={to_c.round(3)}  "
          f"dot={float(np.dot(fwd/np.linalg.norm(fwd), to_c/np.linalg.norm(to_c))):.3f}")
