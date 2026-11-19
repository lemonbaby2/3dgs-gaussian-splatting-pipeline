"""
从训练好的 splat.ply 渲染长视频（沿真实相机位姿插值，直推 ffmpeg）
用法：
  python render_video.py --result /home/lizp/gs3d/results/garden \
      --ply splat.ply --out out.mp4 --seconds 300 --fps 30
"""
import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
import torch


def load_ply(path, device):
    with open(path, "rb") as f:
        assert f.readline().strip() == b"ply"
        fmt, n, props = None, 0, []
        while True:
            line = f.readline().strip()
            if line.startswith(b"format"):
                fmt = line.split()[1].decode()
            elif line.startswith(b"element vertex"):
                n = int(line.split()[2])
            elif line.startswith(b"property"):
                props.append(line.split()[2].decode())
            elif line == b"end_header":
                break
        assert fmt == "binary_little_endian", fmt
        dtype = np.dtype([(p, "<f4") for p in props])
        data = np.frombuffer(f.read(n * dtype.itemsize), dtype=dtype)

    n_sh = len([p for p in props if p.startswith("f_rest")]) // 3

    def col(nm):
        return data[nm].astype(np.float32)

    means = np.stack([col("x"), col("y"), col("z")], 1)
    scales = np.stack([col("scale_0"), col("scale_1"), col("scale_2")], 1)
    quats = np.stack([col("rot_0"), col("rot_1"), col("rot_2"), col("rot_3")], 1)
    opac = col("opacity")
    sh0 = np.stack([col("f_dc_0"), col("f_dc_1"), col("f_dc_2")], 1)
    if n_sh > 0:
        shN = np.stack([data[f"f_rest_{i}"].astype(np.float32) for i in range(n_sh * 3)], 1)
        shN = shN.reshape(len(means), 3, n_sh).transpose(0, 2, 1)
    else:
        shN = np.zeros((len(means), 0, 3), np.float32)

    t = lambda a: torch.tensor(a, dtype=torch.float32, device=device)
    deg = int(round(math.sqrt(n_sh + 1) - 1)) if n_sh else 0
    print(f"[ply] {len(means)} gaussians, sh_degree={deg}", flush=True)
    return dict(means=t(means), scales=t(scales), quats=t(quats), opacities=t(opac),
                sh0=t(sh0)[:, None, :], shN=t(shN)), deg


def catmull_rom_closed(P, t):
    """闭合 Catmull-Rom，P:[N,D], t:[M] in [0,1)"""
    P = np.concatenate([P[[-1]], P, P[[0]], P[[1]]])
    n = len(P) - 3
    x = t * n
    i = np.floor(x).astype(np.int64)
    f = (x - i)[:, None]
    i = i % n
    p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
    return 0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f ** 2 +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--ply", default="splat.ply")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=300)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--loops", type=float, default=1.0, help="环绕圈数")
    ap.add_argument("--radius_scale", type=float, default=1.8, help="环绕半径 / 相机半径")
    ap.add_argument("--height_scale", type=float, default=0.85, help="环绕高度 / 相机半径")
    ap.add_argument("--radius_breath", type=float, default=0.10)
    ap.add_argument("--push_out", type=float, default=0.06, help="(保留兼容，未使用)")
    ap.add_argument("--crf", type=int, default=22)
    ap.add_argument("--min_opacity", type=float, default=0.0, help="剔除低不透明度浮尘")
    ap.add_argument("--device", default="cuda:1")
    args = ap.parse_args()

    from scipy.spatial.transform import Rotation as SR, Slerp
    from gsplat import rasterization

    dev = args.device
    res = Path(args.result)
    norm = json.loads((res / "norm.json").read_text())
    W, H = int(norm["W"]), int(norm["H"])
    W -= W % 2
    H -= H % 2
    K_t = torch.tensor(np.array(norm["K"][0]), dtype=torch.float32, device=dev)[None]

    c2w = np.array(norm["c2w"], np.float64)          # [N,4,4]
    N = len(c2w)
    centers = c2w[:, :3, 3]
    center = centers.mean(0)
    base_r = float(np.median(np.linalg.norm(centers - center, axis=1)))
    print(f"[traj] {N} cams, base_r={base_r:.3f}", flush=True)

    # 轻微径向外推，避免贴脸（3DGS 只在训练视角附近可靠，外推不能大）
    dirv = centers - center
    dirv /= (np.linalg.norm(dirv, axis=1, keepdims=True) + 1e-9)
    pos = centers + dirv * (base_r * args.push_out)

    # 旋转：闭合 slerp（末尾接回起点），参数与位置严格一致
    rots = SR.from_matrix(c2w[:, :3, :3])
    rots_c = SR.concatenate([rots, rots[0:1]])
    slerp = Slerp(np.arange(N + 1) / N, rots_c)

    splats, deg = load_ply(res / args.ply, dev)
    n0 = splats["means"].shape[0]
    if args.min_opacity > 0:
        keep = torch.sigmoid(splats["opacities"]) >= args.min_opacity
        for k in ["means", "scales", "quats", "opacities", "sh0", "shN"]:
            splats[k] = splats[k][keep]
        print(f"[filter] opacity>={args.min_opacity}: {n0} -> {splats['means'].shape[0]} "
              f"(removed {(1 - keep.float().mean()) * 100:.1f}%)", flush=True)
    colors = torch.cat([splats["sh0"], splats["shN"]], dim=1)
    s_scales = torch.exp(splats["scales"])
    s_opac = torch.sigmoid(splats["opacities"])
    s_quats = torch.nn.functional.normalize(splats["quats"], dim=-1)

    n_frames = int(args.seconds * args.fps)
    print(f"[render] {n_frames} frames @ {W}x{H} fps={args.fps}", flush=True)

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(args.fps), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 沿真实相机轨迹前进（闭合），位置与旋转共用参数 u
    t0 = time.time()
    for i in range(n_frames):
        p = i / max(n_frames - 1, 1)
        u = (p * args.loops) % 1.0
        eye = catmull_rom_closed(pos, np.array([u]))[0]
        R = slerp(u).as_matrix()
        w2c = np.eye(4)
        w2c[:3, :3] = R
        w2c[:3, 3] = -R @ eye

        vm = torch.tensor(w2c, dtype=torch.float32, device=dev)[None]
        with torch.no_grad():
            rgb, alpha, _ = rasterization(
                means=splats["means"], quats=s_quats, scales=s_scales,
                opacities=s_opac, colors=colors,
                viewmats=vm, Ks=K_t, width=W, height=H,
                sh_degree=deg, packed=False, near_plane=0.01, far_plane=1e10)
            img = rgb[0].clamp(0, 1)
        ff.stdin.write((img.cpu().numpy() * 255).astype(np.uint8).tobytes())
        if (i + 1) % 300 == 0:
            el = time.time() - t0
            print(f"  {i+1}/{n_frames}  {el:.0f}s  {((i+1)/el):.1f} fps  "
                  f"eta={(n_frames-(i+1))/((i+1)/el)/60:.1f}m", flush=True)

    ff.stdin.close()
    ff.wait()
    print(f"[done] {args.out}  total={time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
