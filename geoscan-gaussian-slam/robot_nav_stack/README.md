# robot_nav_stack — Go2 定位建图导航规划全栈

基于本机已有的 FAST-LIVO2 实扫数据 + 3DGS/4DGS 权重 + 近一年调研结论，整理出的**可部署算法包骨架**。

> 诚实说明：本包是**集成配置 + 可执行参考实现**，不是从零重写的 SLAM 算法。
> 定位内核依赖上游 `HKU-MARS/FAST-LIVO2`（GPLv2），导航依赖 `Nav2`（BSD-3），
> 3DGS 建图思想来自 `APRIL-ZJU/Gaussian-LIC`（GPL-3）。商用需评估许可证。

## 架构

```
传感器 (Livox Mid360 + RGB + IMU)
        │
        ▼
FAST-LIVO2  ──► /Odometry (位姿) ──► Nav2 (定位输入，无需 amcl)
        │                                    │
        └──► 点云 ──► 3DGS 稠密建图桥接       ├──► Global Planner (Navfn/A*)
              (gaussian_to_costmap.py)       ├──► Local Controller (DWB)
                     │                        └──► /cmd_vel ──► Go2
                     ▼
              占据栅格 (.pgm/.yaml) + 3D 栅格 (.npy)
                     │
                     ▼
              planner3d_astar.py (3D 路径规划参考)
```

## 目录

| 文件 | 作用 |
|---|---|
| `config/fastlio2_odom.yaml` | FAST-LIVO2 定位参数（Go2 + Mid360 + RGB） |
| `config/nav2_params.yaml` | Nav2 导航参数（DWB 控制器 + Navfn 规划器 + 恢复行为） |
| `launch/full_stack.launch.py` | 一键启动定位+建图+导航+RViz |
| `scripts/planner3d_astar.py` | **纯 Python 3D A* 规划器（已实测通过）** |
| `scripts/bridge_3dgs_to_costmap.py` | 3DGS/激光点云 → Nav2 占据栅格转换 |
| `docs/DEPLOY.md` | 部署步骤（上游依赖安装 + 配置） |

## 已验证（本机实测）

```
$ python scripts/planner3d_astar.py --demo
grid=(40,40,12) free=16288 start=(3,3,3) goal=(36,36,3)
PLAN OK: 45 waypoints, length=5.31 m, expanded=1021
```

占据栅格转换脚本用同源融合点云验证：

```
$ python scripts/bridge_3dgs_to_costmap.py --cloud ../web/data/fusion_3dgs_dense.bin --out maps/room
points=150000 → 2D grid + 3D grid + Nav2 map yaml
```

## 未验证 / 需实机

- FAST-LIVO2 在真实 Go2 + Mid360 上的在线运行（本机只有离线 bag 回放数据）
- Nav2 与 Go2 底盘 `/cmd_vel` 的实际对接
- 3DGS 后端与 FAST-LIVO2 位姿的实时同步（当前是松耦合设计）

这些不是「已跑通」的部分，部署到实机时需要现场标定与联调。

## 依赖安装（Ubuntu 22.04 + ROS2 Humble）

```bash
# 1. FAST-LIVO2 (定位内核)
git clone https://github.com/HKU-MARS/FAST-LIVO2 ~/ws/src/fast_livo
cd ~/ws && colcon build --packages-select fast_livo

# 2. Nav2
sudo apt install ros-humble-nav2-bringup ros-humble-navigation2

# 3. 本包
cp -r robot_nav_stack ~/ws/src/
cd ~/ws && colcon build --packages-select robot_nav_stack

# 4. 启动
source ~/ws/install/setup.bash
ros2 launch robot_nav_stack full_stack.launch.py use_sim:=false
```

详见 `docs/DEPLOY.md`。
