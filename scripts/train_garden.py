"""
GeoScan 3DGS 复现 —— 精简训练脚本（gsplat 后端）
不依赖 gsplat examples 的 viewer/fused-ssim，只用核心 API。

数据：COLMAP 格式（cameras.bin / images.bin / points3D.bin + images/）
用法：
  python train_garden.py --data_dir /home/lizp/gs3d/data/garden --images images_4 \
      --out /home/lizp/gs3d/results/garden --steps 30000
"""
import argparse
import json
import math
import os
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


# ---------------------------------------------------------------- COLMAP 读取
def qvec2rotmat(q):
    w, x, y, z = q
    return np.array([
        [1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * w * z, 2 * x * z + 2 * w * y],
        [2 * x * y + 2 * w * z, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * w * x],
        [2 * x * z - 2 * w * y, 2 * y * z + 2 * w * x, 1 - 2 * x * x - 2 * y * y],
    ])


def read_cameras_bin(path):
    cams = {}
    with open(path, "rb") as f:
        n = np.fromfile(f, np.uint64, 1)[0]
        for _ in range(n):
            cid = np.fromfile(f, np.int32, 1)[0]
            model_id = np.fromfile(f, np.int32, 1)[0]
            w = np.fromfile(f, np.uint64, 1)[0]
            h = np.fromfile(f, np.uint64, 1)[0]
            npar = {0: 3, 1: 4, 2: 4, 3: 5, 4: 8, 5: 8, 6: 12, 7: 5, 8: 4, 9: 5, 10: 12}[model_id]
            params = np.fromfile(f, np.float64, npar)
            cams[cid] = dict(model=model_id, w=int(w), h=int(h), params=params)
    return cams


def read_images_bin(path):
    imgs = {}
    with open(path, "rb") as f:
        n = np.fromfile(f, np.uint64, 1)[0]
        for _ in range(n):
            iid = np.fromfile(f, np.int32, 1)[0]
            qvec = np.fromfile(f, np.float64, 4)
            tvec = np.fromfile(f, np.float64, 3)
            cid = np.fromfile(f, np.int32, 1)[0]
            name = b""
            while True:
                ch = f.read(1)
                if ch == b"\x00":
                    break
                name += ch
            npt = np.fromfile(f, np.uint64, 1)[0]
            f.seek(int(npt) * 24, 1)
            imgs[iid] = dict(qvec=qvec, tvec=tvec, cam=cid, name=name.decode())
    return imgs


def read_points3d_bin(path):
    xyz, rgb = [], []
    with open(path, "rb") as f:
        n = np.fromfile(f, np.uint64, 1)[0]
        for _ in range(n):
            f.seek(8, 1)                       # point3D_id (uint64)
            xyz.append(np.fromfile(f, np.float64, 3))
            rgb.append(np.fromfile(f, np.uint8, 3))
            f.seek(8, 1)                       # error (double)
            track_len = int(np.fromfile(f, np.uint64, 1)[0])
            f.seek(track_len * 8, 1)           # track: (image_id int32, point2D_idx int32)
    return np.array(xyz, np.float64), np.array(rgb, np.uint8)


def camera_intrinsics(cam, target_scale):
    p = cam["params"]
    model = cam["model"]
    w, h = cam["w"] * target_scale, cam["h"] * target_scale
    if model in (0, 2):        # SIMPLE_PINHOLE / SIMPLE_RADIAL
        f, cx, cy = p[0], p[1], p[2]
        fx = fy = f
        dist = p[3:4] if model == 2 else np.zeros(1)
        kind = "simple_radial"
    elif model == 1:           # PINHOLE
        fx, fy, cx, cy = p[0], p[1], p[2], p[3]
        dist = np.zeros(1)
        kind = "pinhole"
    elif model == 4:           # OPENCV
        fx, fy, cx, cy = p[0], p[1], p[2], p[3]
        dist = p[4:8]
        kind = "opencv"
    elif model == 3:           # RADIAL
        f, cx, cy = p[0], p[1], p[2]
        fx = fy = f
        dist = p[3:5]
        kind = "radial"
    else:
        raise ValueError(f"unsupported camera model {model}")
    fx *= target_scale; fy *= target_scale
    cx *= target_scale; cy *= target_scale
    K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], np.float64)
    return K, dict(kind=kind, dist=dist), int(round(w)), int(round(h))


def load_scene(data_dir, images_sub, test_every=8, downscale=1.0):
    data_dir = Path(data_dir)
    sparse = data_dir / "sparse" / "0"
    cams = read_cameras_bin(sparse / "cameras.bin")
    imgs = read_images_bin(sparse / "images.bin")
    xyz, rgb = read_points3d_bin(sparse / "points3D.bin")

    items = []
    for iid, im in imgs.items():
        cam = cams[im["cam"]]
        K, dinfo, W, H = camera_intrinsics(cam, downscale)
        R = qvec2rotmat(im["qvec"])            # world -> camera
        t = im["tvec"]
        w2c = np.eye(4)
        w2c[:3, :3] = R
        w2c[:3, 3] = t
        c2w = np.linalg.inv(w2c)
        items.append(dict(name=im["name"], K=K, w2c=w2c, c2w=c2w, W=W, H=H,
                          dinfo=dinfo, src_w=cam["w"], src_h=cam["h"]))
    items.sort(key=lambda x: x["name"])
    print(f"[scene] {len(items)} cameras, {len(xyz)} sparse points, "
          f"cam model={cams[list(cams)[0]]['model']}, size={items[0]['src_w']}x{items[0]['src_h']}", flush=True)

    # ---- 归一化：以相机中心均值居中，按平均半径缩放（对齐 3DGS 官方做法）
    centers = np.stack([it["c2w"][:3, 3] for it in items])
    center = centers.mean(axis=0)
    avg_radius = np.linalg.norm(centers - center, axis=1).mean()
    radius = float(avg_radius * 1.1)
    T = np.eye(4)
    T[:3, :3] *= 1.0 / radius
    T[:3, 3] = -center / radius
    print(f"[norm] center={center.round(3)} radius={radius:.3f}", flush=True)

    for it in items:
        it["w2c"] = it["w2c"] @ np.linalg.inv(T)
        it["c2w"] = np.linalg.inv(it["w2c"])

    xyz_n = (xyz - center) / radius
    rgb_f = rgb.astype(np.float32) / 255.0

    # ---- 划分 train/test
    train, test = [], []
    for i, it in enumerate(items):
        (test if i % test_every == 0 else train).append(it)
    print(f"[split] train={len(train)} test={len(test)}", flush=True)

    # ---- 载入并去畸变图像
    idir = data_dir / images_sub

    def load_img(it):
        p = idir / it["name"]
        img = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(p)
        # COLMAP 声明分辨率与实际图像不一致时，按比例修正 K
        ih, iw = img.shape[0], img.shape[1]
        if (iw, ih) != (it["src_w"], it["src_h"]):
            sx = iw / it["src_w"]
            sy = ih / it["src_h"]
            K = it["K"].copy()
            K[0, :] *= sx
            K[1, :] *= sy
            it["K"] = K
            it["src_w"], it["src_h"] = iw, ih
            it["W"], it["H"] = iw, ih
            it["fixed"] = True
        dinfo = it["dinfo"]
        if dinfo["kind"] != "pinhole":
            K = it["K"]
            if dinfo["kind"] == "simple_radial":
                d = np.array([dinfo["dist"][0], 0, 0, 0], np.float64)
            elif dinfo["kind"] == "radial":
                d = np.array([dinfo["dist"][0], dinfo["dist"][1], 0, 0], np.float64)
            else:
                d = np.asarray(dinfo["dist"], np.float64).reshape(-1)[:4]
            img = cv2.undistort(img, K, d)
        if downscale != 1.0:
            img = cv2.resize(img, (it["W"], it["H"]), interpolation=cv2.INTER_AREA)
        return img

    for it in train + test:
        it["img"] = load_img(it)
    nfix = sum(1 for it in train + test if it.get("fixed"))
    print(f"[img] loaded {len(train)+len(test)} images, {nfix} needed K rescale, "
          f"final {train[0]['img'].shape[1]}x{train[0]['img'].shape[0]}", flush=True)
    return dict(train=train, test=test, points=xyz_n, colors=rgb_f, T=T, radius=radius)


# ---------------------------------------------------------------- 模型
C0 = 0.28209479177387814


def rgb_to_sh(rgb):
    return (rgb - 0.5) / C0


def build_splats(points, colors):
    from scipy.spatial import cKDTree
    N = len(points)
    tree = cKDTree(points)
    dists, _ = tree.query(points, k=4)
    nn_dist = dists[:, 1:].mean(axis=1)
    nn_dist = np.clip(nn_dist, 1e-4, None)

    params = {
        "means": nn.Parameter(torch.tensor(points, dtype=torch.float32)),
        "scales": nn.Parameter(torch.log(torch.tensor(nn_dist, dtype=torch.float32))[:, None].repeat(1, 3)),
        "quats": nn.Parameter(torch.tensor([[1.0, 0, 0, 0]], dtype=torch.float32).repeat(N, 1)),
        "opacities": nn.Parameter(torch.logit(torch.full((N,), 0.1, dtype=torch.float32))),
        "sh0": nn.Parameter(rgb_to_sh(torch.tensor(colors, dtype=torch.float32))[:, None, :]),
        "shN": nn.Parameter(torch.zeros(N, 15, 3, dtype=torch.float32)),
    }
    print(f"[init] {N} gaussians", flush=True)
    return params


def make_optimizers(params, lrs):
    return {
        "means": torch.optim.Adam([params["means"]], lr=lrs["means"], eps=1e-15),
        "scales": torch.optim.Adam([params["scales"]], lr=lrs["scales"], eps=1e-15),
        "quats": torch.optim.Adam([params["quats"]], lr=lrs["quats"], eps=1e-15),
        "opacities": torch.optim.Adam([params["opacities"]], lr=lrs["opacities"], eps=1e-15),
        "sh0": torch.optim.Adam([params["sh0"]], lr=lrs["sh0"], eps=1e-15),
        "shN": torch.optim.Adam([params["shN"]], lr=lrs["shN"], eps=1e-15),
    }


# ---------------------------------------------------------------- 训练
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_dir", required=True)
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--out", required=True)
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--downscale", type=float, default=1.0)
    ap.add_argument("--test_every", type=int, default=8)
    ap.add_argument("--sh_degree", type=int, default=3)
    ap.add_argument("--device", default="cuda:1")
    ap.add_argument("--save_every", type=int, default=5000)
    ap.add_argument("--log_every", type=int, default=100)
    ap.add_argument("--random_bkgd", type=float, default=0.0,
                    help="随机背景强度(官方 True 用 rand(1,3));0=关闭")
    ap.add_argument("--sh_interval", type=int, default=1000,
                    help="每 N 步提升一级 SH degree")
    args = ap.parse_args()

    from gsplat import rasterization, export_splats
    from gsplat.strategy import DefaultStrategy

    torch.manual_seed(42)
    np.random.seed(42)
    dev = args.device
    di = int(args.device.split(":")[-1]) if ":" in args.device else 0
    print(f"[gpu] {torch.cuda.get_device_name(di)}  cap={torch.cuda.get_device_capability(di)}", flush=True)

    scene = load_scene(args.data_dir, args.images, args.test_every, args.downscale)
    train, test = scene["train"], scene["test"]
    H, W = train[0]["H"], train[0]["W"]
    print(f"[res] {W}x{H}", flush=True)

    params = build_splats(scene["points"], scene["colors"])
    for k in params:
        params[k] = nn.Parameter(params[k].detach().to(dev))

    # 官方 means_lr=1.6e-4 * scene_scale，作用于【未归一化】坐标。
    # 本脚本点云已除以 radius 归一化到 ~1.1，等效 lr 应为 1.6e-4*1.1。
    # 上一版误用 1.6e-3*1.1（大 10 倍）→ 高斯爆炸到 4.8M、PSNR 衰减。
    lrs = dict(means=1.6e-4 * 1.1, scales=5e-3, quats=1e-3,
               opacities=5e-2, sh0=2.5e-3, shN=2.5e-3 / 20)
    opts = make_optimizers(params, lrs)

    strategy = DefaultStrategy(
        prune_opa=0.005, grow_grad2d=0.0002, grow_scale3d=0.01,
        prune_scale3d=0.1, refine_start_iter=500, refine_stop_iter=15000,
        reset_every=3000, refine_every=100, verbose=True,
    )
    strategy.check_sanity(params, opts)
    state = strategy.initialize_state(scene_scale=scene["radius"])

    # 预转 tensor
    for it in train + test:
        it["K_t"] = torch.tensor(it["K"], dtype=torch.float32, device=dev)
        it["w2c_t"] = torch.tensor(it["w2c"], dtype=torch.float32, device=dev)
        it["img_t"] = torch.tensor(cv2.cvtColor(it["img"], cv2.COLOR_BGR2RGB),
                                   dtype=torch.float32, device=dev) / 255.0

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "cfg.json").write_text(json.dumps(vars(args), indent=2))
    # 保存归一化参数与相机位姿，供渲染脚本复用
    (out / "norm.json").write_text(json.dumps(dict(
        radius=scene["radius"],
        T=scene["T"].tolist(),
        H=H, W=W, sh_degree=args.sh_degree,
        c2w=[it["c2w"].tolist() for it in train],
        K=[it["K"].tolist() for it in train],
    ), indent=1))

    t0 = time.time()
    # 随机采样：每轮打乱顺序（官方 DataLoader shuffle 行为）
    g = torch.Generator().manual_seed(1234)
    perm = torch.randperm(len(train), generator=g).tolist()
    pi = 0
    for step in range(1, args.steps + 1):
        if pi >= len(perm):
            perm = torch.randperm(len(train), generator=g).tolist()
            pi = 0
        it = train[perm[pi]]; pi += 1
        K = it["K_t"][None]
        viewmat = it["w2c_t"][None]
        gt = it["img_t"][None]                          # [1,H,W,3] NHWC

        # SH 渐进：官方 min(step//interval, sh_degree)
        sh_deg = min(step // args.sh_interval, args.sh_degree)
        renders, alphas, info = rasterization(
            means=params["means"],
            quats=F.normalize(params["quats"]),
            scales=torch.exp(params["scales"]),
            opacities=torch.sigmoid(params["opacities"]),
            colors=torch.cat([params["sh0"], params["shN"]], dim=1),
            viewmats=viewmat, Ks=K, width=W, height=H,
            sh_degree=sh_deg, packed=False,
            near_plane=0.01, far_plane=1e10,
        )
        # 随机背景：colors + bkgd*(1-alpha)，抑制透明漂浮高斯
        if args.random_bkgd > 0:
            bkgd = torch.rand(1, 3, device=dev) * args.random_bkgd
            renders = renders + bkgd * (1.0 - alphas)

        strategy.step_pre_backward(params, opts, state, step, info)

        l1 = (renders - gt).abs().mean()
        ssim = 1.0 - _ssim(renders.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2))
        loss = 0.8 * l1 + 0.2 * ssim
        loss.backward()
        strategy.step_post_backward(params, opts, state, step, info, packed=False)
        for o in opts.values():
            o.step()
            o.zero_grad(set_to_none=True)

        if step % args.log_every == 0 or step == 1:
            with torch.no_grad():
                psnr = -10 * torch.log10(F.mse_loss(renders.clamp(0, 1), gt))
            dt = time.time() - t0
            print(f"[{step:6d}/{args.steps}] loss={loss.item():.4f} l1={l1.item():.4f} "
                  f"psnr={psnr.item():.2f} N={params['means'].shape[0]} "
                  f"{dt/step*1000:.0f}ms/it elapsed={dt/60:.1f}m", flush=True)
        if step % args.save_every == 0:
            _save(params, out / f"ckpt_{step}.ply", args.sh_degree)

    _save(params, out / "splat.ply", args.sh_degree)
    print(f"[done] {time.time()-t0:.0f}s  -> {out/'splat.ply'}", flush=True)


def _ssim(x, y, C1=0.01 ** 2, C2=0.03 ** 2):
    mu_x = F.avg_pool2d(x, 11, 1, 5)
    mu_y = F.avg_pool2d(y, 11, 1, 5)
    sx = F.avg_pool2d(x * x, 11, 1, 5) - mu_x ** 2
    sy = F.avg_pool2d(y * y, 11, 1, 5) - mu_y ** 2
    sxy = F.avg_pool2d(x * y, 11, 1, 5) - mu_x * mu_y
    s = ((2 * mu_x * mu_y + C1) * (2 * sxy + C2)) / ((mu_x ** 2 + mu_y ** 2 + C1) * (sx + sy + C2))
    return s.mean()


def _save(params, path, sh_degree):
    from gsplat import export_splats
    with torch.no_grad():
        export_splats(
            means=params["means"].detach(),
            scales=params["scales"].detach(),
            quats=params["quats"].detach(),
            opacities=params["opacities"].detach(),
            sh0=params["sh0"].detach(),
            shN=params["shN"].detach(),
            format="ply", save_to=str(path),
        )
    print(f"[saved] {path}", flush=True)


if __name__ == "__main__":
    main()
