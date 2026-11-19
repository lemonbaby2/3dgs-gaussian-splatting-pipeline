"""
带相机重排序的长视频渲染（沿真实相机位姿插值，直推 ffmpeg）。
解决 COLMAP 原始顺序存在突跳导致视频瞬移的问题：TSP 2-opt 重排相机成平滑闭合环。
用法：
  python render_video_smooth.py --result .../room_v2 --ply ckpt_4000.ply \
      --out room.mp4 --seconds 180 --fps 24 --reorder tsp
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from scipy.spatial.transform import Rotation as SR, Slerp

from render_video import load_ply, catmull_rom_closed


def reorder_tsp(c2w, n_iter=60):
    """最近邻 + 2-opt 求平滑闭合相机路径。代价 = 位置距离 + 0.05*旋转角(度)。"""
    pos = c2w[:, :3, 3]
    rots = SR.from_matrix(c2w[:, :3, :3])
    N = len(pos)
    pd = np.linalg.norm(pos[:, None] - pos[None, :], axis=2)
    rd = np.zeros((N, N), np.float32)
    for i in range(N):
        rd[i] = (rots[i].inv() * rots).magnitude() * 180 / np.pi
    # 平衡量级：位置中位~0.044, 旋转中位~5°，0.005*5=0.025 与位置同量级
    D = pd + 0.005 * rd

    order = [0]
    unused = set(range(1, N))
    while unused:
        last = order[-1]
        nxt = min(unused, key=lambda j: D[last, j])
        order.append(nxt)
        unused.remove(nxt)
    order = np.array(order)

    for _ in range(n_iter):
        improved = False
        for i in range(1, N - 1):
            for k in range(i + 1, N):
                a, b = order[i - 1], order[i]
                c, d = order[k], order[(k + 1) % N]
                if D[a, c] + D[b, d] + 1e-9 < D[a, b] + D[c, d]:
                    order[i:k + 1] = order[i:k + 1][::-1]
                    improved = True
        if not improved:
            break
    return c2w[order], order


def reorder_angle(c2w):
    """按相机相对中心的角度排序（适用于单纯环绕场景）。"""
    pos = c2w[:, :3, 3]
    center = pos.mean(0)
    v = pos - center
    ang = np.arctan2(v[:, 2], v[:, 0])
    return c2w[np.argsort(ang)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--ply", default="splat.ply")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=180)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--loops", type=float, default=1.0)
    ap.add_argument("--push_out", type=float, default=0.08)
    ap.add_argument("--crf", type=int, default=22)
    ap.add_argument("--min_opacity", type=float, default=0.10)
    ap.add_argument("--reorder", choices=["tsp", "angle", "smooth", "none"], default="smooth")
    ap.add_argument("--pos_interp", choices=["lerp", "catmull"], default="lerp",
                    help="lerp=相机连线上线性插值(室内防穿墙); catmull=样条(户外更顺)")
    ap.add_argument("--norm", default="norm.json", help="norm 文件名(可用 norm_good.json)")
    ap.add_argument("--min_std", type=float, default=0.0,
                    help="在线防纯色：帧std低于此值则复用上一帧(0=关闭,室内建议0.10)")
    ap.add_argument("--device", default="cuda:1")
    args = ap.parse_args()

    from gsplat import rasterization

    dev = args.device
    res = Path(args.result)
    norm = json.loads((res / args.norm).read_text())
    W, H = int(norm["W"]), int(norm["H"])
    W -= W % 2
    H -= H % 2
    K_t = torch.tensor(np.array(norm["K"][0]), dtype=torch.float32, device=dev)[None]

    c2w = np.array(norm["c2w"], np.float64)
    if args.reorder == "tsp":
        c2w, order = reorder_tsp(c2w)
        print(f"[reorder] TSP 2-opt applied, first 12 order={order[:12].tolist()}", flush=True)
    elif args.reorder == "angle":
        c2w = reorder_angle(c2w)
        print("[reorder] angle sort applied", flush=True)
    elif args.reorder == "smooth":
        # 保留 COLMAP 采集顺序（本身连续），只剔除旋转 outlier 相机
        # 与前后邻帧旋转角差都 > 45° 的相机视为建错位姿，插值会甩头
        rots_all = SR.from_matrix(c2w[:, :3, :3])
        dif = (rots_all[:-1].inv() * rots_all[1:]).magnitude() * 180 / np.pi
        pos_all = c2w[:, :3, 3]
        pdif = np.linalg.norm(np.diff(pos_all, axis=0), axis=1)
        n = len(c2w)
        drop = set()
        # 旋转突跳 > 40° 的相机（跳变后的那帧 i+1）剔除
        for i in range(n - 1):
            if dif[i] > 40:
                drop.add(i + 1)
        keep = [i for i in range(n) if i not in drop]
        c2w = c2w[keep]
        print(f"[reorder] smooth: 剔除 {len(drop)} 个旋转突跳相机 {sorted(drop)[:20]}", flush=True)

    N = len(c2w)
    centers = c2w[:, :3, 3]
    center = centers.mean(0)
    base_r = float(np.median(np.linalg.norm(centers - center, axis=1)))
    # 检查重排序后的平滑度
    d = np.linalg.norm(np.diff(centers, axis=0), axis=1)
    print(f"[traj] {N} cams, base_r={base_r:.3f}, pos-step median={np.median(d):.4f} max={d.max():.4f}", flush=True)

    dirv = centers - center
    dirv /= (np.linalg.norm(dirv, axis=1, keepdims=True) + 1e-9)
    pos = centers + dirv * (base_r * args.push_out)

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
    print(f"[render] {n_frames} frames @ {W}x{H} fps={args.fps} pos_interp={args.pos_interp}", flush=True)

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(args.fps), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def lerp_pos(u):
        """相邻真实相机之间线性插值，保证相机始终在轨迹线段上，不穿墙。"""
        x = u * N
        i0 = int(np.floor(x)) % N
        i1 = (i0 + 1) % N
        f = x - np.floor(x)
        return (1 - f) * pos[i0] + f * pos[i1]

    t0 = time.time()
    prev = None
    replaced = 0
    for i in range(n_frames):
        p = i / max(n_frames - 1, 1)
        u = (p * args.loops) % 1.0
        if args.pos_interp == "lerp":
            eye = lerp_pos(u)
        else:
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
        # 在线防纯色：插值中间位姿可能正对墙面，std 极低 -> 复用上一帧
        if args.min_std > 0:
            s = img.std().item()
            if s < args.min_std and prev is not None:
                img = prev
                replaced += 1
            else:
                prev = img
        ff.stdin.write((img.cpu().numpy() * 255).astype(np.uint8).tobytes())
        if (i + 1) % 600 == 0:
            el = time.time() - t0
            print(f"  {i+1}/{n_frames}  {el:.0f}s  {((i+1)/el):.1f} fps  replaced={replaced}", flush=True)
    print(f"[guard] 纯色帧复用 {replaced}/{n_frames} ({replaced/n_frames*100:.1f}%)", flush=True)

    ff.stdin.close()
    ff.wait()
    print(f"[done] {args.out}  total={time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
