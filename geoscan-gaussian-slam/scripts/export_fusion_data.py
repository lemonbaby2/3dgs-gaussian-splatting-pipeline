#!/usr/bin/env python3
"""
导出「COLMAP 视觉点云 + 3DGS 稠密高斯」同源融合数据。
在 WSL Ubuntu-22.04 中运行（有 numpy）。

输出紧凑二进制：magic(4) + n(uint32) + [x,y,z float32 + r,g,b uint8] * n
每点 15 字节，与 web/data/*.bin 格式一致，便于共用渲染器。

用法：
  python3 export_fusion_data.py --colmap /home/lizp/gs3d/data/room/sparse/0/points3D.bin \
      --ply /home/lizp/gs3d/results/room_v2/ckpt_4000.ply \
      --out /mnt/d/workbuddy\ output/三维高斯/geoscan-gaussian-slam/web/data
"""
import argparse
import struct
import numpy as np
from pathlib import Path

MAGIC = 0x50434C44  # 'DLCP' little-endian


def read_colmap_points3d(path):
    """解析 COLMAP points3D.bin -> xyz(n,3) float64, rgb(n,3) uint8"""
    with open(path, "rb") as f:
        data = f.read()
    off = 0
    n = struct.unpack_from("<Q", data, off)[0]; off += 8
    xyz = np.empty((n, 3), dtype=np.float64)
    rgb = np.empty((n, 3), dtype=np.uint8)
    i = 0
    while i < n:
        # id uint64, xyz 3*float64, rgb 3*uint8, error float64, track_len uint64
        off += 8  # point3D_id
        x, y, z = struct.unpack_from("<ddd", data, off); off += 24
        r, g, b = struct.unpack_from("<BBB", data, off); off += 3
        off += 8  # error
        tlen = struct.unpack_from("<Q", data, off)[0]; off += 8
        off += tlen * 8  # (image_id uint32, point2D_idx uint32) * tlen = 8 bytes
        xyz[i] = (x, y, z)
        rgb[i] = (r, g, b)
        i += 1
    return xyz, rgb


def read_ply_gaussians(path, max_points=150000):
    """解析 3DGS PLY -> 高斯中心 xyz + SH0 转 RGB。按 opacity 过滤后均匀抽样。"""
    with open(path, "rb") as f:
        # 读 header
        header = b""
        while True:
            line = f.readline()
            header += line
            if line.strip() == b"end_header":
                break
        text = header.decode("ascii", errors="ignore")
        n = int([l for l in text.splitlines() if l.startswith("element vertex")][0].split()[-1])
        props = [l.split()[2] for l in text.splitlines() if l.startswith("property ")]
        # 建立字段偏移
        offsets = {}
        cur = 0
        for p in props:
            offsets[p] = cur
            cur += {"float": 4, "uchar": 1, "uint8": 1, "int": 4, "short": 2}[{"float":"float","uchar":"uchar","uint8":"uchar","int":"int","short":"short"}.get(p,"float")]
        stride = cur
        # 流式读取（避免 248MB 全入内存）
        need_fdc = all(k in offsets for k in ("f_dc_0", "f_dc_1", "f_dc_2"))
        op_idx = offsets.get("opacity")
        # 先扫一遍收集候选（opacity>0.5）
        data = np.fromfile(f, dtype=np.uint8, count=n * stride).reshape(n, stride)
        xyz = data[:, 0:12].copy().view("<f4").reshape(n, 3)
        if need_fdc:
            fdc = np.stack([
                data[:, offsets["f_dc_0"]:offsets["f_dc_0"]+4].copy().view("<f4").ravel(),
                data[:, offsets["f_dc_1"]:offsets["f_dc_1"]+4].copy().view("<f4").ravel(),
                data[:, offsets["f_dc_2"]:offsets["f_dc_2"]+4].copy().view("<f4").ravel(),
            ], axis=1)
            # SH0 -> RGB: c0=0.28209479, color = 0.5 + SH_C0 * fdc
            rgb = np.clip(0.5 + 0.28209479177387814 * fdc, 0, 1)
            rgb = (rgb * 255).astype(np.uint8)
        else:
            rgb = np.full((n, 3), 180, dtype=np.uint8)
        if op_idx is not None:
            op = data[:, op_idx:op_idx+4].copy().view("<f4").ravel()
            mask = op > 0.5
        else:
            mask = np.ones(n, dtype=bool)
        xyz, rgb = xyz[mask], rgb[mask]
    # 均匀抽样
    if len(xyz) > max_points:
        idx = np.linspace(0, len(xyz)-1, max_points).astype(int)
        xyz, rgb = xyz[idx], rgb[idx]
    return xyz, rgb


def write_bin(path, xyz, rgb):
    xyz = np.asarray(xyz, dtype="<f4")
    rgb = np.asarray(rgb, dtype=np.uint8)
    n = len(xyz)
    with open(path, "wb") as f:
        f.write(struct.pack("<II", MAGIC, n))
        for i in range(n):
            f.write(struct.pack("<fff", *xyz[i]))
            f.write(bytes(rgb[i]))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--colmap", required=True)
    ap.add_argument("--ply", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-points", type=int, default=150000)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print("[1/3] 解析 COLMAP 视觉点云...")
    vx, vc = read_colmap_points3d(args.colmap)
    print(f"  视觉点: {len(vx)}")
    print("[2/3] 解析 3DGS 稠密高斯...")
    gx, gc = read_ply_gaussians(args.ply, args.max_points)
    print(f"  高斯点(抽样): {len(gx)}")

    n1 = write_bin(out / "fusion_visual_points.bin", vx, vc)
    n2 = write_bin(out / "fusion_3dgs_dense.bin", gx, gc)
    print(f"[3/3] 导出完成: visual={n1}, dense={n2}")
    # 元数据
    import json
    meta = {
        "scene": "room (mipnerf360)",
        "source_colmap": args.colmap,
        "source_ply": args.ply,
        "visual_points": n1,
        "dense_points": n2,
        "note": "同源场景: COLMAP SfM 稀疏点 + 3DGS 稠密高斯中心，坐标同一世界系，可直接叠加",
    }
    (out / "fusion_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
