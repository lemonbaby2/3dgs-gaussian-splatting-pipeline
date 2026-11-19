"""渲染若干测试视角拼图，快速目视验证画质。"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, "/home/lizp/gs3d")
from render_video import load_ply                      # noqa: E402
from gsplat import rasterization                       # noqa: E402

dev = "cuda:1"
res = Path("/home/lizp/gs3d/results/room")
ply = sys.argv[1] if len(sys.argv) > 1 else "ckpt_2000.ply"
splats, deg = load_ply(res / ply, dev)
colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
s_scales = torch.exp(splats["scales"])
s_opac = torch.sigmoid(splats["opacities"])
s_quats = F.normalize(splats["quats"], dim=-1)

norm = json.loads((res / "norm.json").read_text())
W, H = int(norm["W"]), int(norm["H"])
W -= W % 2
H -= H % 2
K = torch.tensor(np.array(norm["K"][0]), dtype=torch.float32, device=dev)[None]
c2w = np.array(norm["c2w"], np.float64)
N = len(c2w)
idxs = np.linspace(0, N - 1, 8).astype(int)

tiles = []
with torch.no_grad():
    for i in idxs:
        w2c = np.linalg.inv(c2w[i])
        vm = torch.tensor(w2c, dtype=torch.float32, device=dev)[None]
        rgb, alpha, _ = rasterization(
            means=splats["means"], quats=s_quats, scales=s_scales,
            opacities=s_opac, colors=colors,
            viewmats=vm, Ks=K, width=W, height=H,
            sh_degree=deg, packed=False, near_plane=0.01, far_plane=1e10)
        img = (rgb[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
        cv2.putText(img, f"cam {i}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(img)

row1 = np.hstack(tiles[:4])
row2 = np.hstack(tiles[4:])
grid = np.vstack([row1, row2])
out = "/mnt/d/workbuddy output/三维高斯/output/room_still_test.png"
cv2.imwrite(out, cv2.cvtColor(grid, cv2.COLOR_RGB2BGR))
print(f"[still] saved {out}  {grid.shape}", flush=True)
