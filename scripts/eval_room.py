"""对多个 ckpt 在 test 视角上计算平均 PSNR，择优出片。
复用 train_garden.load_scene 与 render_video.load_ply。"""
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, "/home/lizp/gs3d")
from train_garden import load_scene                    # noqa: E402
from render_video import load_ply                      # noqa: E402
from gsplat import rasterization                       # noqa: E402

dev = "cuda:1"
RES = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/lizp/gs3d/results/room")
CKPTS = sorted(p.name for p in RES.glob("ckpt_*.ply"))
DATA = "/home/lizp/gs3d/data/room"

scene = load_scene(DATA, "images_4", test_every=8, downscale=1.0)
test = scene["test"]
print(f"[eval] {len(test)} test views", flush=True)

# 预转 tensor
for it in test:
    it["K_t"] = torch.tensor(it["K"], dtype=torch.float32, device=dev)[None]
    it["w2c_t"] = torch.tensor(it["w2c"], dtype=torch.float32, device=dev)[None]
    it["img_t"] = torch.tensor(
        __import__("cv2").cvtColor(it["img"], __import__("cv2").COLOR_BGR2RGB),
        dtype=torch.float32, device=dev) / 255.0
H, W = test[0]["H"], test[0]["W"]

results = []
for name in CKPTS:
    p = RES / name
    if not p.exists():
        continue
    splats, deg = load_ply(p, dev)
    colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
    s_scales = torch.exp(splats["scales"])
    s_opac = torch.sigmoid(splats["opacities"])
    s_quats = F.normalize(splats["quats"], dim=-1)
    psnrs = []
    with torch.no_grad():
        for it in test:
            rgb, alpha, _ = rasterization(
                means=splats["means"], quats=s_quats, scales=s_scales,
                opacities=s_opac, colors=colors,
                viewmats=it["w2c_t"], Ks=it["K_t"], width=W, height=H,
                sh_degree=deg, packed=False, near_plane=0.01, far_plane=1e10)
            psnr = -10 * torch.log10(F.mse_loss(rgb[0].clamp(0, 1), it["img_t"]))
            psnrs.append(psnr.item())
    avg = float(np.mean(psnrs))
    med = float(np.median(psnrs))
    results.append((avg, med, name, splats["means"].shape[0]))
    print(f"[eval] {name}: mean={avg:.2f} median={med:.2f} N={splats['means'].shape[0]}", flush=True)

print("\n=== RANK (by mean PSNR) ===", flush=True)
for avg, med, name, n in sorted(results, reverse=True):
    print(f"  {name}: {avg:.2f} dB (median {med:.2f}, {n/1e6:.2f}M GS)", flush=True)
