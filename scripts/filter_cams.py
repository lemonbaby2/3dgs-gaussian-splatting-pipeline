"""渲染所有相机位姿，剔除纯色/崩坏相机，输出好相机子集 norm.json。"""
import json
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from scipy.spatial.transform import Rotation as SR

sys.path.insert(0, "/home/lizp/gs3d")
from render_video import load_ply
from gsplat import rasterization

dev = "cuda:1"
res = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/lizp/gs3d/results/room_v2")
ply = sys.argv[2] if len(sys.argv) > 2 else "ckpt_4000.ply"
norm = json.loads((res / "norm.json").read_text())
W, H = int(norm["W"]), int(norm["H"])
W -= W % 2; H -= H % 2
K = torch.tensor(np.array(norm["K"][0]), dtype=torch.float32, device=dev)[None]
c2w = np.array(norm["c2w"], np.float64)
N = len(c2w)

splats, deg = load_ply(res / ply, dev)
colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
s_scales = torch.exp(splats["scales"]); s_opac = torch.sigmoid(splats["opacities"])
s_quats = F.normalize(splats["quats"], dim=-1)

stats = []
with torch.no_grad():
    for i in range(N):
        vm = torch.tensor(np.linalg.inv(c2w[i]), dtype=torch.float32, device=dev)[None]
        rgb, alpha, _ = rasterization(
            means=splats["means"], quats=s_quats, scales=s_scales,
            opacities=s_opac, colors=colors, viewmats=vm, Ks=K,
            width=W, height=H, sh_degree=deg, packed=False,
            near_plane=0.01, far_plane=1e10)
        img = rgb[0].clamp(0, 1)
        # 单帧质量：像素标准差(纯色=0) + alpha 覆盖
        std = img.std().item()
        cov = (alpha[0] > 0.5).float().mean().item()
        stats.append((std, cov))

stats = np.array(stats)
stds, covs = stats[:, 0], stats[:, 1]
print(f"[quality] std: min={stds.min():.3f} med={np.median(stds):.3f} max={stds.max():.3f}")
print(f"[quality] cov: min={covs.min():.3f} med={np.median(covs):.3f} max={covs.max():.3f}")
# 剔除低纹理帧（相机贴墙/正对纯色面：std 低）。阈值取中位数*0.78
thr = np.median(stds) * 0.78
good = (stds > thr) & (covs > 0.30)
print(f"[filter] std阈值={thr:.3f}, good {good.sum()}/{N}, drop {(~good).sum()}")
bad = np.where(~good)[0]
print(f"[filter] bad cams: {bad.tolist()}")

# 输出好相机 norm（保留原始顺序）
keep = np.where(good)[0]
norm2 = dict(norm)
norm2["c2w"] = [norm["c2w"][int(i)] for i in keep]
if isinstance(norm["K"], list) and len(norm["K"]) == N:
    norm2["K"] = [norm["K"][int(i)] for i in keep]
out = res / "norm_good.json"
out.write_text(json.dumps(norm2))
print(f"[saved] {out}")

# 检查好相机序列连续性
cg = c2w[keep]
d = np.linalg.norm(np.diff(cg[:, :3, 3], axis=0), axis=1)
rg = SR.from_matrix(cg[:, :3, :3])
a = (rg[:-1].inv() * rg[1:]).magnitude() * 180 / np.pi
print(f"[good-traj] pos med={np.median(d):.3f} max={d.max():.3f} | rot med={np.median(a):.1f} max={a.max():.1f} | rot>40°: {(a>40).sum()}")
