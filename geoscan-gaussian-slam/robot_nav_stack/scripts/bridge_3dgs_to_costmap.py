#!/usr/bin/env python3
"""
把 3DGS 稠密高斯点云 / FAST-LIVO2 激光点云转成 Nav2 占据栅格（2D + 3D）。

流程:
  点云 bin (xyz+rgb) → 体素化 → 高度阈值过滤 → 占据栅格 .pgm/.yaml
  同时输出 3D 占据栅格 .npy 供 self.planner3d_astar 使用

用法:
  python bridge_3dgs_to_costmap.py --cloud web/data/fusion_3dgs_dense.bin \
      --out maps/room --resolution 0.1
"""
import argparse
import struct
import numpy as np
from pathlib import Path

MAGIC = 0x50434C44


def load_bin(path):
    b = open(path, "rb").read()
    magic, n = struct.unpack_from("<II", b, 0)
    assert magic == MAGIC
    raw = np.frombuffer(b, dtype=np.uint8, offset=8).reshape(n, 15)
    xyz = np.frombuffer(raw[:, :12].tobytes(), dtype="<f4").reshape(n, 3).astype(np.float64)
    return xyz


def to_occupancy(xyz, resolution=0.1, z_min=0.0, z_max=2.0):
    """体素化 + 高度过滤 → 2D/3D 占据栅格"""
    mask = (xyz[:, 2] >= z_min) & (xyz[:, 2] <= z_max)
    p = xyz[mask]
    # XY 栅格
    xy_min = p[:, :2].min(0)
    xy_idx = np.floor((p[:, :2] - xy_min) / resolution).astype(int)
    w = xy_idx[:, 0].max() + 1
    h = xy_idx[:, 1].max() + 1
    grid2d = np.zeros((h, w), dtype=np.uint8)
    grid2d[xy_idx[:, 1], xy_idx[:, 0]] = 100
    # 3D 栅格（Z 分层）
    z_idx = np.floor((p[:, 2] - z_min) / resolution).astype(int)
    zd = z_idx.max() + 1
    grid3d = np.zeros((w, h, min(zd, 30)), dtype=np.uint8)
    valid = z_idx < 30
    grid3d[xy_idx[valid, 0], xy_idx[valid, 1], z_idx[valid]] = 1
    return grid2d, grid3d, xy_min


def write_pgm(grid, path):
    """写 PGM5 灰度占据图（Nav2 map_server 格式：0=占据,255=空闲）"""
    h, w = grid.shape
    inv = 255 - np.clip(grid, 0, 255).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(f"P5\n{w} {h}\n255\n".encode())
        f.write(inv.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--resolution", type=float, default=0.1)
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    print("[1/3] 加载点云...")
    xyz = load_bin(args.cloud)
    print(f"  points={len(xyz)}")
    print("[2/3] 体素化占据栅格...")
    g2, g3, origin = to_occupancy(xyz, args.resolution)
    print(f"  2D grid={g2.shape}, 3D grid={g3.shape}, origin={origin.round(2)}")
    print("[3/3] 写 Nav2 地图...")
    pgm = Path(str(out) + ".pgm")
    yaml_p = Path(str(out) + ".yaml")
    npy = Path(str(out) + "_3d.npy")
    write_pgm(g2, pgm)
    np.save(npy, g3)
    yaml = f"""image: {pgm.name}
resolution: {args.resolution}
origin: [{origin[0]:.3f}, {origin[1]:.3f}, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
"""
    yaml_p.write_text(yaml)
    print(f"OK: {pgm.name} / {yaml_p.name} / {npy.name}")


if __name__ == "__main__":
    main()
