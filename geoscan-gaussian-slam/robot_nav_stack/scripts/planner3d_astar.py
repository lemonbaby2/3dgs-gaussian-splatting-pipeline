#!/usr/bin/env python3
"""
3D A* 路径规划器（纯 numpy，无 ROS2 依赖，可直接运行验证）。

用于宇树 Go2 + 3DGS 占据栅格的全局路径规划参考实现。
3DGS 稠密点云 → 体素占据栅格 → A* 搜索 → 平滑路径。

运行:
  python planner3d_astar.py --demo
  python planner3d_astar.py --grid 40 40 12
"""
import argparse
import heapq
import numpy as np
from dataclasses import dataclass, field


@dataclass(order=True)
class Node:
    f: float
    g: float = field(compare=False)
    idx: tuple = field(compare=False)
    parent: tuple = field(default=None, compare=False)


class AStar3D:
    """3D 网格 A*，支持对角移动与代价权重。"""

    # 26 邻域（含对角）
    NEIGHBORS = [
        (dx, dy, dz)
        for dz in (-1, 0, 1)
        for dy in (-1, 0, 1)
        for dx in (-1, 0, 1)
        if not (dx == dy == dz == 0)
    ]

    def __init__(self, grid, resolution=0.1, allow_diagonal=True):
        self.grid = grid.astype(np.uint8)  # 0=free, 1=occupied
        self.shape = grid.shape
        self.res = resolution
        if not allow_diagonal:
            self.NEIGHBORS = [n for n in self.NEIGHBORS if sum(a != 0 for a in n) == 1]

    def _in_bounds(self, i):
        x, y, z = i
        return 0 <= x < self.shape[0] and 0 <= y < self.shape[1] and 0 <= z < self.shape[2]

    def _free(self, i):
        return self.grid[i] == 0

    def _h(self, a, b):
        # 八度启发式（对角线距离）
        dx, dy, dz = abs(a[0]-b[0]), abs(a[1]-b[1]), abs(a[2]-b[2])
        dmin, dmid, dmax = sorted([dx, dy, dz])
        return (dmax - dmid) + 1.414 * (dmid - dmin) + 1.732 * dmin

    def _cost(self, a, b):
        dx, dy, dz = abs(a[0]-b[0]), abs(a[1]-b[1]), abs(a[2]-b[2])
        dmin, dmid, dmax = sorted([dx, dy, dz])
        return (dmax - dmid) + 1.414 * (dmid - dmin) + 1.732 * dmin

    def plan(self, start, goal, max_expand=200000):
        if not self._free(start) or not self._free(goal):
            return None, []
        openq = [Node(self._h(start, goal), 0.0, start)]
        best = {start: 0.0}
        came = {}
        expanded = 0
        while openq and expanded < max_expand:
            cur = heapq.heappop(openq)
            if cur.idx == goal:
                path = [goal]
                while path[-1] in came:
                    path.append(came[path[-1]])
                return path[::-1], [expanded]
            if cur.g > best.get(cur.idx, float('inf')):
                continue
            expanded += 1
            for d in self.NEIGHBORS:
                nb = (cur.idx[0]+d[0], cur.idx[1]+d[1], cur.idx[2]+d[2])
                if not self._in_bounds(nb) or not self._free(nb):
                    continue
                # 禁止穿角（对角移动时相邻两轴必须可通行）
                if sum(a != 0 for a in d) > 1:
                    if not self._free((cur.idx[0]+d[0], cur.idx[1], cur.idx[2])):
                        continue
                    if not self._free((cur.idx[0], cur.idx[1]+d[1], cur.idx[2])):
                        continue
                ng = cur.g + self._cost(cur.idx, nb)
                if ng < best.get(nb, float('inf')):
                    best[nb] = ng
                    came[nb] = cur.idx
                    heapq.heappush(openq, Node(ng + self._h(nb, goal), ng, nb))
        return None, [expanded]


def demo(grid_shape=(40, 40, 12)):
    rng = np.random.default_rng(42)
    grid = np.zeros(grid_shape, dtype=np.uint8)
    # 障碍墙（模拟 room 场景里的家具/墙体），留门洞保证可达
    grid[10:12, :, :] = 1
    grid[:, :, 0] = 1  # 地面层不可走
    # 第二道墙：只挡中间一段，两侧留通道
    grid[24:26, 8:32, :] = 1
    # 门洞
    grid[10:12, 20:24, :] = 0
    start = (3, 3, 3)
    goal = (grid_shape[0]-4, grid_shape[1]-4, 3)
    grid[start] = 0
    grid[goal] = 0

    astar = AStar3D(grid, resolution=0.1)
    path, stats = astar.plan(start, goal)
    print(f"grid={grid_shape} free={int((grid==0).sum())} start={start} goal={goal}")
    if path:
        diff = np.array(path[1:]) - np.array(path[:-1])
        segs = np.sqrt((diff ** 2).sum(axis=1)) * 0.1
        print(f"PLAN OK: {len(path)} waypoints, length={segs.sum():.2f} m, expanded={stats[0]}")
        print(f"  first5={path[:5]}")
        print(f"  last5={path[-5:]}")
    else:
        print(f"PLAN FAILED: expanded={stats[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--grid", nargs=3, type=int, default=[40, 40, 12])
    args = ap.parse_args()
    demo(tuple(args.grid))


if __name__ == "__main__":
    main()
