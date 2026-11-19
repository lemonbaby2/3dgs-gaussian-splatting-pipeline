"""快速判定哪个世界轴是"上"：从候选方向俯视场景中心各渲一帧"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch

sys.path.insert(0, "/home/lizp/gs3d")
from render_video import load_ply
from gsplat import rasterization

res = Path("/home/lizp/gs3d/results/garden")
norm = json.loads((res / "norm.json").read_text())
W, H = norm["W"], norm["H"]
K = np.array(norm["K"][0])
c2w = np.array(norm["c2w"])
center = c2w[:, :3, 3].mean(0)
base_r = float(np.median(np.linalg.norm(c2w[:, :3, 3] - center, axis=1)))
dev = "cuda:1"

splats, deg = load_ply(res / "ckpt_6000.ply", dev)
keep = torch.sigmoid(splats["opacities"]) >= 0.06
for k in ["means", "scales", "quats", "opacities", "sh0", "shN"]:
    splats[k] = splats[k][keep]
colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
sc = torch.exp(splats["scales"]); op = torch.sigmoid(splats["opacities"])
qt = torch.nn.functional.normalize(splats["quats"], dim=-1)
K_t = torch.tensor(K, dtype=torch.float32, device=dev)[None]
print("kept gaussians:", splats["means"].shape[0])

cands = {
    "z_up": np.array([0.0, 0, 1]),
    "y_up": np.array([0.0, 1, 0]),
    "x_up": np.array([1.0, 0, 0]),
    "cam_neg_y": -c2w[:, :3, 1].mean(0),
}
outdir = Path("/home/lizp/gs3d/results/axis")
outdir.mkdir(exist_ok=True)

for name, up in cands.items():
    up = up / (np.linalg.norm(up) + 1e-9)
    # 侧上方 45 度看中心
    tmp = np.array([1.0, 0, 0]) if abs(up[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(up, tmp); e1 /= (np.linalg.norm(e1) + 1e-9)
    eye = center + e1 * (base_r * 1.4) + up * (base_r * 1.1)
    fwd = center - eye; fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up); right /= (np.linalg.norm(right) + 1e-9)
    down = np.cross(fwd, right)
    w2c = np.eye(4)
    w2c[:3, :3] = np.stack([right, down, fwd])
    w2c[:3, 3] = -w2c[:3, :3] @ eye
    vm = torch.tensor(w2c, dtype=torch.float32, device=dev)[None]
    with torch.no_grad():
        rgb, alpha, _ = rasterization(splats["means"], qt, sc, op, colors, vm, K_t,
                                      W, H, sh_degree=deg, packed=False,
                                      near_plane=0.01, far_plane=1e10)
    img = (rgb[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
    p = outdir / f"{name}.png"
    cv2.imwrite(str(p), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print(f"  {name}: alpha={float(alpha.mean()):.3f} -> {p}")
