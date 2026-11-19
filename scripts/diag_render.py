"""诊断：渲染一张训练视图，和 GT 对比，看差在哪"""
import json
import sys
from pathlib import Path

import cv2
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
print(f"W={W} H={H} n_gauss={splats['means'].shape[0]} sh_deg={deg}")
print("means range:", splats["means"].min(0).values.tolist(), splats["means"].max(0).values.tolist())
print("opacity mean:", float(splats["opacities"].sigmoid().mean()))
print("scale (exp) median:", splats["scales"].exp().median(0).values.tolist())
print("K:", K.tolist())
print("cam0 center:", c2w[0][:3, 3].tolist())
print("cam centers spread:", np.linalg.norm(c2w[:, :3, 3] - c2w[:, :3, 3].mean(0), axis=1).mean())

from gsplat import rasterization
K_t = torch.tensor(K, dtype=torch.float32, device=dev)[None]
colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)

for idx in [0, 40, 90]:
    w2c = np.linalg.inv(c2w[idx])
    vm = torch.tensor(w2c, dtype=torch.float32, device=dev)[None]
    with torch.no_grad():
        rgb, alpha, _ = rasterization(
            splats["means"], splats["quats"], splats["scales"], splats["opacities"],
            colors, vm, K_t, W, H, sh_degree=deg, packed=False, near_plane=0.01, far_plane=1e10)
    img = (rgb[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
    a = alpha[0].cpu().numpy()
    cv2.imwrite(f"/home/lizp/gs3d/results/diag_render_{idx}.png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print(f"  cam{idx}: alpha_mean={a.mean():.3f} rgb_mean={img.mean():.1f}")

# 存 GT
import os
idata = Path("/home/lizp/gs3d/data/garden/images_4")
names = sorted(os.listdir(idata))
gt = cv2.imread(str(idata / names[0]))
cv2.imwrite("/home/lizp/gs3d/results/diag_gt_0.png", gt)
print("gt_mean:", gt.mean(), "gt size:", gt.shape)
