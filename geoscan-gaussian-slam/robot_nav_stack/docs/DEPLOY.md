# 部署指南：Go2 + Livox + 3DGS 全栈

## 0. 硬件与坐标约定

| 传感器 | 型号 | 话题 | 坐标系 |
|---|---|---|---|
| 激光雷达 | Livox Mid360 | `/livox/lidar` | lidar |
| IMU | Mid360 内置 | `/livox/imu` | body |
| RGB | Go2 前置相机 | `/camera/image_raw` | camera |

坐标系：`world`（地图）→ `body`（机体）→ `lidar`/`camera`。
FAST-LIVO2 发布 `world→body` 的 `/Odometry`，Nav2 用它替代 amcl。

## 1. 安装上游依赖

```bash
# --- FAST-LIVO2 (GPLv2, 定位内核) ---
cd ~/ws/src
git clone https://github.com/HKU-MARS/FAST-LIVO2.git fast_livo
# 按上游 README 安装 livox_ros_driver2 / Sophus / Eigen
cd ~/ws && colcon build --packages-select fast_livo --symlink-install

# --- Nav2 (BSD-3) ---
sudo apt install ros-humble-navigation2 ros-humble-nav2-bringup

# --- 3DGS 可视化（可选，桌面端）---
# RVizSplat 或 glsplat，用于 RViz2 内实时显示高斯地图
```

## 2. 配置标定

1. **外参标定**：Livox↔IMU 用 `fast_livo` 的 `lidar_to_imu` 工具；相机↔LiDAR 用 `Kalibr` 或棋盘格联合标定。
2. **时间同步**：硬件同步最好；否则设 `time_sync_en=true` 并标定 `time_offset_lidar_to_imu`。
3. **盲区**：`blind: 0.3`（Mid360 近场），按实机调整。
4. **地图分辨率**：`voxel_size: 0.25`（定位），占据栅格 `resolution: 0.1`（规划），按场景调整。

## 3. 建图流程

```bash
# 首次建图：录制 rosbag → 离线跑 FAST-LIVO2 → 导出点云
ros2 bag record /livox/lidar /livox/imu /camera/image_raw -o go2_session
ros2 launch fast_livo mapping.launch.py

# 点云 → Nav2 占据栅格
python3 robot_nav_stack/scripts/bridge_3dgs_to_costmap.py \
    --cloud web/data/fusion_3dgs_dense.bin \
    --out robot_nav_stack/maps/room \
    --resolution 0.1

# 3DGS 稠密建图（离线，桌面 GPU）
# 用 SfM 点云初始化 + FAST-LIVO2 位姿监督，参考 Gaussian-LIC 架构
# 见 docs/01_融合方案_FASTLIVO2与高斯建图.md
```

## 4. 导航规划

```bash
# 一键启动（定位 + 建图桥接 + Nav2 + RViz）
ros2 launch robot_nav_stack full_stack.launch.py use_sim:=false

# 在 RViz2 中：
#   1. 用 "2D Goal Pose" 给目标点
#   2. Nav2 自动全局规划（Navfn/A*）+ 局部控制（DWB）
#   3. 观察 /cmd_vel 输出到 Go2 底盘

# 独立测试 3D A* 规划器（无需 ROS2）
python3 robot_nav_stack/scripts/planner3d_astar.py --demo
```

## 5. Go2 底盘对接

宇树 Go2 通过 `unitree_ros2` 或 `unitree_sdk2` 接入：

```bash
git clone https://github.com/unitreeRobotics/unitree_ros2
# /cmd_vel (geometry_msgs/Twist) → Go2 运动控制
# 注意：Go2 的坐标系与 ROS 约定可能相反，需 remap 或取反
```

## 6. 已知限制（诚实清单）

| 项 | 状态 | 说明 |
|---|---|---|
| FAST-LIVO2 在线定位 | 未实机验证 | 本机只有离线 bag 数据 |
| 3DGS 实时增量建图 | 研究阶段 | Gaussian-LIC2 代码未放，当前松耦合方案 |
| 4DGS 动态建图 | 仅离线 | 机载算力不足，只做动态标记 |
| ATE/RPE 精度基准 | 未完成 | 之前只有可视化与自建仿真基线 |
| Go2 实机导航 | 未验证 | 需现场标定与联调 |

## 7. 许可证

- FAST-LIVO2: GPLv2（商用需授权）
- Gaussian-LIC: GPL-3（商用需评估传染性）
- Nav2: BSD-3（商用友好）
- legbot_3D_Nav: Apache-2（商用友好）
- 本包配置与参考实现: MIT
