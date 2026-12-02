#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_web_data.py
把本机已有的真实实验数据导出为网页可高效加载的紧凑二进制格式。

数据来源（全部为本机已跑通的实验产物，只读）：
  1) 3DGS Lego 静态高斯    : 达闼交付包 ros2_ws/.../3dgs_lego_static.npz
  2) 4DGS BouncingBalls 动态: 达闼交付包 ros2_ws/.../4dgs_bouncingballs_dynamic.npz
  3) FAST-LIVO2 激光点云    : slam_fusion_results tar.gz 中的 world_cloud_sample.csv
  4) FAST-LIVO2 里程计轨迹  : 同上 lio_path.csv

输出二进制点格式（每个点 15 字节，小端）：
  float32 x, float32 y, float32 z, uint8 r, uint8 g, uint8 b
文件头：uint32 magic(0x50434C44 'DLCP'), uint32 point_count
相机/机器人轨迹单独输出为 JSON。

用法：
  python export_web_data.py --src-root <达闼交付包根> --slam-dir <解压的SLAM结果目录> --out <web/data>
"""
import argparse
import json
import os
import struct
from pathlib import Path

import numpy as np

MAGIC = 0x50434C44  # 'DLCP' little endian
MAX_POINTS = 200000  # 单文件最多点数，超出随机降采样保证网页流畅


def write_points_bin(path: Path, xyz: np.ndarray, rgb: np.ndarray):
    xyz = np.asarray(xyz, dtype=np.float32).reshape(-1, 3)
    rgb = np.asarray(rgb, dtype=np.uint8).reshape(-1, 3)
    n = min(len(xyz), len(rgb))
    xyz, rgb = xyz[:n], rgb[:n]
    if n > MAX_POINTS:
        idx = np.random.default_rng(42).choice(n, MAX_POINTS, replace=False)
        idx.sort()
        xyz, rgb = xyz[idx], rgb[idx]
        n = MAX_POINTS
    with open(path, "wb") as f:
        f.write(struct.pack("<II", MAGIC, n))
        # 逐点交错写入，避免整块 concat 造成额外内存峰值
        batch = 20000
        for s in range(0, n, batch):
            e = min(s + batch, n)
            coords = xyz[s:e]
            cols = rgb[s:e]
            buf = bytearray()
            for (x, y, z), (r, g, b) in zip(coords, cols):
                buf += struct.pack("<fffBBB", float(x), float(y), float(z),
                                   int(r), int(g), int(b))
            f.write(buf)
    return n


def export_static(npz_path: Path, out: Path):
    d = np.load(npz_path, allow_pickle=True)
    xyz, rgb = d["xyz"], d["rgb"]
    cam = d["camera_path"]
    n = write_points_bin(out / "static_3dgs.bin", xyz, rgb)
    meta = dict(kind="static_3dgs", title="3DGS · Lego（NeRF Synthetic）",
                points=n, cameras=len(cam),
                color_mode="rgb",
                desc="graphdeco-inria 官方 3DGS，30k 迭代，297,556 高斯；"
                     "此处导出高斯中心点云（上限 20 万）。")
    (out / "static_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "static_cameras.json").write_text(
        json.dumps(cam.reshape(-1, 3).tolist()), encoding="utf-8")
    print(f"[OK] static_3dgs.bin  points={n}  cameras={len(cam)}")
    return meta


def export_dynamic(npz_path: Path, out: Path):
    d = np.load(npz_path, allow_pickle=True)
    xyz, rgb, cam = d["xyz"], d["rgb"], d["camera_path"]
    frames, pts, _ = xyz.shape
    frames_written = []
    # 每帧单独写一个 bin，网页按时间轴切换加载，避免一次性 40 万点
    for t in range(frames):
        fn = f"dyn_4dgs_{t:03d}.bin"
        n = write_points_bin(out / fn, xyz[t], rgb[t])
        frames_written.append(dict(file=fn, points=n, t=t))
    meta = dict(kind="dynamic_4dgs", title="4DGS · Bouncing Balls（D-NeRF）",
                frames=frames, points_per_frame=pts,
                color_mode="rgb",
                fps_hint=6,
                desc="hustvl/4DGaussians，20k 迭代，逐时间戳变形场；"
                     "导出 20 个时间采样帧的高斯中心点云。",
                frame_files=frames_written)
    (out / "dynamic_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "dynamic_cameras.json").write_text(
        json.dumps(cam.reshape(-1, 3).tolist()), encoding="utf-8")
    print(f"[OK] dynamic 4dgs  frames={frames}  pts/frame={pts}")
    return meta


def export_fastlio(cloud_csv: Path, path_csv: Path, out: Path):
    cloud = np.loadtxt(cloud_csv, delimiter=",", skiprows=1, dtype=np.float32)
    xyz, intensity = cloud[:, :3], cloud[:, 3]
    # 强度映射为灰度 RGB，突出激光反射强度（类 GeoSLAM 扫描仪着色）
    g = np.clip(intensity / max(intensity.max(), 1e-6), 0, 1)
    gray = (g * 255).astype(np.uint8)
    rgb = np.stack([gray, gray, gray], axis=1)
    n = write_points_bin(out / "fastlio2_cloud.bin", xyz, rgb)

    poses = np.loadtxt(path_csv, delimiter=",", skiprows=1, dtype=np.float64)
    traj = []
    for row in poses:
        stamp, x, y, z, qx, qy, qz, qw = row[:8]
        traj.append([float(x), float(y), float(z)])
    (out / "fastlio2_trajectory.json").write_text(
        json.dumps(dict(kind="fastlio2_trajectory",
                        title="FAST-LIVO2 里程计轨迹",
                        points=len(traj),
                        xyz=traj), ensure_ascii=False), encoding="utf-8")

    meta = dict(kind="fastlio2_cloud", title="FAST-LIVO2 激光点云（真实扫描）",
                points=n, color_mode="intensity",
                desc="FAST-LIVO2 在室内白墙场景的实际激光扫描，"
                     "按反射强度灰度着色；位姿 197 帧。")
    (out / "fastlio2_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] fastlio2_cloud.bin points={n}  traj={len(traj)}")
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True,
                    help="达闼交付包根目录")
    ap.add_argument("--slam-dir", required=True,
                    help="含 world_cloud_sample.csv 与 lio_path.csv 的目录")
    ap.add_argument("--out", required=True, help="web/data 输出目录")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(args.src_root)
    slam = Path(args.slam_dir)
    data_dir = root / "ros2_ws/src/gaussian_ros_viz/data"

    manifest = dict(generated_by="export_web_data.py", scenes=[])
    manifest["scenes"].append(export_static(data_dir / "3dgs_lego_static.npz", out))
    manifest["scenes"].append(export_dynamic(data_dir / "4dgs_bouncingballs_dynamic.npz", out))
    manifest["scenes"].append(export_fastlio(
        slam / "world_cloud_sample.csv", slam / "lio_path.csv", out))
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] manifest.json written to {out}")


if __name__ == "__main__":
    main()
