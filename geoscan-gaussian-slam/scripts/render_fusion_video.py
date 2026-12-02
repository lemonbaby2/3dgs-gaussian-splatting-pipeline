#!/usr/bin/env python3
"""
渲染「视觉点云 + 3DGS 稠密高斯」融合视频。

数据源（同源 room 场景，世界坐标一致，可直接叠加）：
  fusion_visual_points.bin  COLMAP SfM 稀疏视觉点 (112627)
  fusion_3dgs_dense.bin     3DGS 稠密高斯中心   (150000)

三幕结构：
  Act1 视觉点云 · COLMAP SfM    稀疏几何骨架（青色）
  Act2 稠密重建 · 3DGS          稠密彩色高斯
  Act3 融合建图 · GS-SLAM       两者叠加 + 扫描面 + 轨迹

用 numpy 透视投影 + 累加光栅化（比 PIL 逐点快 10x），PIL 绘字幕/HUD。
输出帧序列 PNG，再用 ffmpeg 编码 MP4。
"""
import argparse
import struct
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

MAGIC = 0x50434C44
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

# 画布
W, H = 960, 540
FPS = 24


def load_bin(path):
    b = open(path, "rb").read()
    magic, n = struct.unpack_from("<II", b, 0)
    assert magic == MAGIC, f"bad magic {path}"
    raw = np.frombuffer(b, dtype=np.uint8, offset=8).reshape(n, 15)
    xyz = np.frombuffer(raw[:, :12].tobytes(), dtype="<f4").reshape(n, 3).astype(np.float64)
    rgb = raw[:, 12:15].astype(np.float64)
    return xyz, rgb


def normalize(xyz, center=None, scale=None):
    if center is None:
        center = (xyz.min(0) + xyz.max(0)) / 2
    if scale is None:
        extent = xyz.max(0) - xyz.min(0)
        scale = 1.0 / max(extent.max() * 0.5, 1e-6)
    return (xyz - center) * scale, center, scale


def project(xyz, yaw, pitch, dist, focal):
    """绕 Y 轴 yaw + 绕 X 轴 pitch 旋转后透视投影。返回 (sx,sy,depth,visible)"""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    # yaw around Y
    x1 = xyz[:, 0] * cy - xyz[:, 2] * sy
    z1 = xyz[:, 0] * sy + xyz[:, 2] * cy
    y1 = xyz[:, 1]
    # pitch around X
    y2 = y1 * cp - z1 * sp
    z2 = y1 * sp + z1 * cp
    zc = z2 + dist
    vis = zc > 0.05
    zc_safe = np.where(vis, zc, 1.0)
    sx = W / 2 + focal * x1 / zc_safe
    sy_ = H / 2 - focal * y2 / zc_safe
    vis &= (sx >= 0) & (sx < W) & (sy_ >= 0) & (sy_ < H)
    return sx, sy_, zc, vis


def rasterize(xyz, rgb, sx, sy, depth, vis, buf, weight,
              point_size=1, tint=None, depth_shade=True):
    """把点累加到浮点 RGB buffer。weight 控制强度，tint 为 (r,g,b) 乘性着色。"""
    idx = np.nonzero(vis)[0]
    if len(idx) == 0:
        return
    # 深度着色：近处亮，远处暗
    d = depth[idx]
    if depth_shade:
        dmin, dmax = np.percentile(d, 2), np.percentile(d, 98)
        shade = np.clip(1.25 - 0.75 * (d - dmin) / max(dmax - dmin, 1e-6), 0.35, 1.25)
    else:
        shade = np.ones_like(d)
    cols = rgb[idx] / 255.0 * shade[:, None]
    if tint is not None:
        cols = cols * np.array(tint, dtype=float)[None, :]
    px = np.clip(sx[idx].astype(int), 0, W - 1)
    py = np.clip(sy[idx].astype(int), 0, H - 1)
    w = weight * shade
    for dy in range(-point_size + 1, point_size):
        for dx in range(-point_size + 1, point_size):
            x2 = np.clip(px + dx, 0, W - 1)
            y2 = np.clip(py + dy, 0, H - 1)
            np.add.at(buf, (y2, x2, 0), cols[:, 0] * w / (abs(dx) + abs(dy) + 1))
            np.add.at(buf, (y2, x2, 1), cols[:, 1] * w / (abs(dx) + abs(dy) + 1))
            np.add.at(buf, (y2, x2, 2), cols[:, 2] * w / (abs(dx) + abs(dy) + 1))


def tone_map(buf, gamma=0.85):
    out = np.clip(buf, 0, 1)
    out = out ** gamma
    return (out * 255).astype(np.uint8)


def get_font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def draw_hud(img, act, title, subtitle, frame, total, stats):
    d = ImageDraw.Draw(img, "RGBA")
    # 顶部渐变遮罩
    d.rectangle([0, 0, W, 96], fill=(6, 10, 18, 200))
    d.rectangle([0, H - 74, W, H], fill=(6, 10, 18, 210))
    # 标题
    d.text((28, 16), title, font=get_font(30, True), fill=(235, 245, 255, 255))
    d.text((30, 56), subtitle, font=get_font(16), fill=(120, 200, 235, 255))
    # Act 标识
    tag = f"ACT {act}/3"
    d.rounded_rectangle([W - 128, 18, W - 24, 52], radius=8, fill=(20, 90, 130, 220))
    d.text((W - 114, 25), tag, font=get_font(18, True), fill=(255, 255, 255, 255))
    # 底部统计
    d.text((28, H - 58), stats, font=get_font(16), fill=(150, 210, 235, 255))
    d.text((28, H - 32), "GeoScan GS-SLAM Studio  |  Room / COLMAP + 3DGS Fusion",
           font=get_font(13), fill=(110, 140, 165, 255))
    # 进度条
    p = frame / max(total - 1, 1)
    d.rectangle([W - 300, H - 30, W - 28, H - 22], fill=(40, 60, 80, 255))
    d.rectangle([W - 300, H - 30, W - 300 + int(272 * p), H - 22], fill=(60, 190, 230, 255))
    d.text((W - 300, H - 54), f"{frame}/{total}  {FPS}fps", font=get_font(13), fill=(150, 200, 225, 255))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="D:/workbuddy output/三维高斯/geoscan-gaussian-slam/web/data")
    ap.add_argument("--out", default="D:/workbuddy output/三维高斯/geoscan-gaussian-slam/output/frames")
    ap.add_argument("--seconds", type=float, default=9.0, help="每幕秒数")
    ap.add_argument("--fps", type=int, default=FPS)
    args = ap.parse_args()

    data = Path(args.data)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print("[1/4] 加载同源点云...")
    vx, vc = load_bin(data / "fusion_visual_points.bin")
    gx, gc_raw = load_bin(data / "fusion_3dgs_dense.bin")
    gc = gc_raw.copy()  # 保留原始颜色供自归一化用
    print(f"  视觉点={len(vx)}, 稠密高斯={len(gx)}")

    # 用分位数联合范围做统一归一化（裁掉离群点，保证配准叠加且主体铺满画面）
    allxyz = np.vstack([vx, gx])
    lo = np.percentile(allxyz, 2, axis=0)
    hi = np.percentile(allxyz, 98, axis=0)
    ctr = (lo + hi) / 2
    ext = hi - lo
    scl = 1.0 / max(ext.max() * 0.55, 1e-6)

    def norm_clip(a, c, s):
        z = (a - c) * s
        # 裁掉极端离群点（归一化后 >3 的）
        m = np.all(np.abs(z) < 3.0, axis=1)
        return z[m], m

    # 联合归一化（act1/act3 融合配准用，保证同源坐标叠加）
    vn, vmask = norm_clip(vx, ctr, scl)
    gn, gmask = norm_clip(gx, ctr, scl)
    vc = vc[vmask]
    gc = gc[gmask]
    # 稠密点云自身归一化（act2 单独展示用，让主体铺满画面）
    glo = np.percentile(gx, 2, axis=0)
    ghi = np.percentile(gx, 98, axis=0)
    gctr = (glo + ghi) / 2
    gext = ghi - glo
    gscl = 1.0 / max(gext.max() * 0.55, 1e-6)
    gz = (gx - gctr) * gscl
    gsmask = np.all(np.abs(gz) < 3.0, axis=1)
    gn_self = gz[gsmask]
    gc_self = gc_raw[gsmask]  # gc_raw 是原始颜色，未被联合 mask 过滤
    print(f"  联合归一化 center={ctr.round(2)}, scale={scl:.2f}, 裁剪后 visual={len(vn)}, dense={len(gn)}")
    print(f"  稠密自归一化 center={gctr.round(2)}, scale={gscl:.2f}, 点={len(gn_self)}")

    # 稀疏点抽样到 45k，稠密点抽样到 60k（渲染速度）
    def subsample(a, c, n):
        if len(a) <= n:
            return a, c
        idx = np.linspace(0, len(a) - 1, n).astype(int)
        return a[idx], c[idx]
    vr, vc = subsample(vn, vc, 45000)
    gr, gc = subsample(gn, gc, 60000)

    frames_per_act = int(args.seconds * args.fps)
    total = frames_per_act * 3
    focal = 780
    dist = 2.6

    acts = [
        (1, "视觉点云 · COLMAP SfM", "稀疏几何骨架 / 112,627 视觉匹配点 / 相机位姿解算",
         lambda f, n: dict(yaw=0.3 + 2.2 * f / n, pitch=-0.12, scan=False, mode="visual")),
        (2, "稠密重建 · 3D Gaussian Splatting", "稠密彩色高斯 / 150,000 采样点 / PSNR 24.49 dB",
         lambda f, n: dict(yaw=2.5 + 2.0 * f / n, pitch=-0.10, scan=False, mode="dense")),
        (3, "融合建图 · GS-SLAM Fusion", "同源坐标叠加 / 视觉几何 + 稠密外观 / 扫描面动态巡检",
         lambda f, n: dict(yaw=0.2 + 3.4 * f / n, pitch=-0.08, scan=True, mode="fusion")),
    ]

    print(f"[2/4] 渲染 {total} 帧 ({args.fps}fps, {args.seconds}s/幕)...")
    for fi in range(total):
        ai = fi // frames_per_act
        lf = fi % frames_per_act
        act, title, subtitle, camfn = acts[ai]
        cam = camfn(lf, frames_per_act)

        buf = np.zeros((H, W, 3), dtype=np.float32)
        # 背景微弱网格基底
        buf[:, :, 0] += 0.012; buf[:, :, 1] += 0.020; buf[:, :, 2] += 0.035

        sv, sy_v, dv, vv = project(vr, cam["yaw"], cam["pitch"], dist, focal)
        sg, sy_g, dg, vg = project(gr, cam["yaw"], cam["pitch"], dist, focal)
        # act2 用稠密自归一化版本（铺满画面）；act1/act3 用联合归一化（配准叠加）
        if cam["mode"] == "dense":
            gsr, gcr = subsample(gn_self, gc_self, 60000)
            sg2, sy_g2, dg2, vg2 = project(gsr, cam["yaw"], cam["pitch"], dist, focal)

        if cam["mode"] == "visual":
            # 青色着色稀疏点
            rasterize(vr, vc, sv, sy_v, dv, vv, buf, 1.0, tint=(0.45, 0.85, 1.0), point_size=2)
            stats = f"Visual points: {len(vr):,}  |  yaw={cam['yaw']:.2f} rad"
        elif cam["mode"] == "dense":
            rasterize(gsr, gcr, sg2, sy_g2, dg2, vg2, buf, 1.0, point_size=2)
            stats = f"Dense Gaussians: {len(gsr):,}  |  yaw={cam['yaw']:.2f} rad"
        else:
            # 融合：稠密做底 + 视觉点叠加高亮
            rasterize(gr, gc, sg, sy_g, dg, vg, buf, 0.85, point_size=2)
            rasterize(vr, vc, sv, sy_v, dv, vv, buf, 1.4, tint=(0.30, 0.95, 1.0), point_size=2)
            # 扫描面：沿 X 方向扫过的亮带
            if cam["scan"]:
                sweep = -1.0 + 2.0 * (lf / frames_per_act)
                band = np.abs(vr[:, 0] - sweep) < 0.12
                if band.any():
                    bx = np.clip(sv[band].astype(int), 0, W - 1)
                    by = np.clip(sy_v[band].astype(int), 0, H - 1)
                    np.add.at(buf, (by, bx, 0), 0.25)
                    np.add.at(buf, (by, bx, 1), 0.75)
                    np.add.at(buf, (by, bx, 2), 0.95)
            stats = f"Fusion: {len(gr):,} dense + {len(vr):,} visual  |  sweep={sweep if cam['scan'] else 0:.2f}"

        arr = tone_map(buf)
        img = Image.fromarray(arr, "RGB")
        img = draw_hud(img, act, title, subtitle, fi, total, stats)
        img.save(out / f"f_{fi:05d}.png")

        if fi % 48 == 0:
            print(f"  {fi}/{total}  act={act}")
    print(f"[3/4] 帧序列完成: {out}")

    # ffmpeg 编码（输出到项目根 output/）
    mp4 = data.parent.parent / "output" / "3DGS_视觉点云融合_ROOM.mp4"
    mp4.parent.mkdir(parents=True, exist_ok=True)
    print(f"[4/4] 编码 {mp4}")
    import subprocess
    cmd = [
        "ffmpeg", "-y", "-framerate", str(args.fps),
        "-i", str(out / "f_%05d.png"),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FFMPEG ERROR:", r.stderr[-1500:])
    else:
        print(f"OK: {mp4}  size={mp4.stat().st_size/1e6:.1f}MB")


if __name__ == "__main__":
    main()
