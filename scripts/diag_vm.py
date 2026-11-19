import inspect
import json
from pathlib import Path
import sys

import numpy as np
import torch

sys.path.insert(0, "/home/lizp/gs3d")
from render_video import load_ply
from gsplat import rasterization

doc = rasterization.__doc__ or ""
print("=== rasterization doc (viewmats part) ===")
for line in doc.split("\n"):
    if any(k in line.lower() for k in ["viewmat", "world", "camera", "ks ", "intrinsic"]):
        print("  ", line.strip()[:160])

res = Path("/home/lizp/gs3d/results/_probe")
norm = json.loads((res / "norm.json").read_text())
W, H = norm["W"], norm["H"]
c2w = np.array(norm["c2w"])
K = np.array(norm["K"][0])
dev = "cuda:1"
splats, deg = load_ply(res / "splat.ply", dev)
colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
K_t = torch.tensor(K, dtype=torch.float32, device=dev)[None]


def try_render(tag, vm_np, near, far, opacity_scale=1.0):
    vm = torch.tensor(vm_np, dtype=torch.float32, device=dev)[None]
    with torch.no_grad():
        rgb, alpha, info = rasterization(
            splats["means"], splats["quats"], splats["scales"],
            splats["opacities"] * opacity_scale if opacity_scale != 1.0 else splats["opacities"],
            colors, vm, K_t, W, H, sh_degree=deg, packed=False,
            near_plane=near, far_plane=far)
    print(f"  {tag:28s} alpha_mean={float(alpha.mean()):.5f} rgb_mean={float(rgb.mean()):.4f} "
          f"radii_shape={tuple(info['radii'].shape) if 'radii' in info else '?'} "
          f"radii_max={int(info['radii'].max()) if 'radii' in info else '?'}")
    return float(alpha.mean())


w2c0 = np.linalg.inv(c2w[0])
print("\n=== test render cam0 ===")
try_render("w2c  near0.01", w2c0, 0.01, 1e10)
try_render("c2w  near0.01", c2w[0], 0.01, 1e10)
try_render("w2c  near0.001", w2c0, 0.001, 1e10)
try_render("w2c  near0.01 op=x10", w2c0, 0.01, 1e10, opacity_scale=10.0)

# 用内参反推：如果 c2w 正确，则相机到点距离分布
print("\n=== scale stats ===")
s = splats["scales"].exp()
print("  scale p50/p95:", float(s.median()), float(s.flatten().quantile(0.95)))
print("  opacity raw p50:", float(splats["opacities"].median()), "sigmoid:", float(splats["opacities"].sigmoid().median()))
print("  sh0 mean:", float(splats["sh0"].mean()), "shN absmean:", float(splats["shN"].abs().mean()))
