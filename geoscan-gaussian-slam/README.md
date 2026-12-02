# GeoScan GS-SLAM Studio

**三维/四维高斯 · 激光点云 · 机械狗 SLAM 融合可视化工作台**

把本机已跑通的真实实验数据（3DGS / 4DGS 权重、FAST-LIVO2 激光点云）导成一个**可直接部署的网页三维查看器**，并附带一套面向宇树 Go2 + Livox 的 SLAM 融合技术路线与 2026 前沿论文分析。

> ⚠️ **边界声明**：本项目是"可视化 + 技术方案 + 真实数据回放"，不是完整的在线 SLAM 系统。
> 网页里所有点云和轨迹都来自本机**已经跑完的实验**，不是实时采集。
> 真正的 ATE/RPE 建图精度基准**尚未完成**，详见 `docs/01` 的诚实边界表。

---

## 一、成果一览

| 资产 | 内容 | 状态 |
|---|---|---|
| 🌐 **Web 三维查看器** | 三场景切换、4D 时间轴、扫描动画、轨迹叠加 | ✅ 可运行 |
| 📦 **真实点云数据** | 12 万 3DGS 点 / 20 帧 4DGS / 8.7 万激光点 | ✅ 已导出（8.9 MB） |
| 📄 **融合方案** | FAST-LIVO2 位姿 + 静态 3DGS 建图 + 动态掩码 | ✅ 完整 |
| 📚 **论文分析** | 2025–2026 7 篇论文，含可核对 arXiv 编号 | ✅ 完整 |
| 🔧 **导出脚本** | npz/csv → 紧凑二进制，可复现 | ✅ 可运行 |

---

## 二、网页快速启动

```bash
cd web
python -m http.server 8080
# 浏览器打开 http://localhost:8080
```

纯静态页面，**无任何 CDN 依赖**（three.js r144 已内置于 `web/vendor/`），可直接部署到 GitHub Pages / Gitee Pages / 任意静态托管。

### 三个数据源

1. **3DGS · Lego** — graphdeco-inria 官方 3DGS，30k 迭代，297,556 高斯（导出 12 万中心点）+ 100 相机位姿
2. **4DGS · Bouncing** — hustvl/4DGaussians，20k 迭代，20 个时间采样帧，可拖动时间轴看动态变形 + 自动播放
3. **FAST-LIVO2 实扫** — 室内白墙场景真实激光扫描，8.76 万点按反射强度灰度着色 + 197 帧里程计轨迹

### 交互

- 左键拖动旋转 / 滚轮缩放 / 右键平移
- 左侧切换场景、开关轨迹与网格、调整点大小
- 4DGS 场景：拖动时间轴或点播放按钮看动态重建
- "扫描仪扫描动画"模拟 GeoSLAM 逐线采集效果

---

## 三、数据从哪来（全部本机已验证）

| 数据 | 原始位置 | 来源实验 |
|---|---|---|
| 3DGS 静态点云 | `达闼机器人SLAM与4DGS复现交付/ros2_ws/.../3dgs_lego_static.npz` | Lego 30k，PSNR 37.41 dB |
| 4DGS 动态点云 | `达闼机器人SLAM与4DGS复现交付/ros2_ws/.../4dgs_bouncingballs_dynamic.npz` | BouncingBalls 20k，PSNR 40.65 dB |
| 激光点云/轨迹 | `slam_fusion_results_20260721_025539.tar.gz` | FAST-LIVO2 室内白墙实扫 |

重新导出数据：

```bash
python scripts/export_web_data.py \
  --src-root "D:/达闼机器人SLAM与4DGS复现交付" \
  --slam-dir "<解压后的SLAM结果目录>" \
  --out web/data
```

二进制点格式（小端）：`[uint32 magic=0x50434C44][uint32 count][每点 f32 xyz + u8 rgb]`

---

## 四、技术路线（结论）

**问：2026 年的 4D 高斯能否用于机械狗 + FAST-LIVO2 激光点云建图？**

答（分层）：

| 能力 | 2026 状态 | 决策 |
|---|---|---|
| 3DGS + LiDAR/惯性紧耦合 SLAM | ✅ 成熟开源（Gaussian-LIC2, arXiv:2507.04004） | **主线直接采用** |
| 开放词汇语义高斯 | ✅ 2025 底出现（OpenMonoGS/LEGO/AOV-GS） | 取语义蒸馏思路 |
| 4DGS 动态 SLAM | 🟡 刚有论文（D²GSLAM, arXiv:2512.09411） | ❌ 无法嵌入式部署 |
| 4DGS + LiDAR 融合 | ❌ 尚无公开工作 | ❌ 不存在 |

**推荐架构**：FAST-LIVO2 独占位姿 → 静态 3DGS 增量建图（激光深度监督）→ SAM/CLIP 语义蒸馏 → 动态物体掩码剔除。把 4DGS 留给离线动态回放与论文展示。

完整论证见 `docs/02_前沿论文分析_2026.md`，落地路线见 `docs/01_融合方案_FASTLIVO2与高斯建图.md`。

---

## 五、目录结构

```
geoscan-gaussian-slam/
├── web/                      静态网页（可直接部署）
│   ├── index.html
│   ├── css/style.css
│   ├── js/app.js             查看器核心（自写轨道控制 + 二进制解析）
│   ├── vendor/three.min.js   three.js r144，MIT
│   └── data/                 8.9 MB 真实点云数据 + manifest
├── scripts/
│   └── export_web_data.py    数据导出（可复现）
├── docs/
│   ├── 01_融合方案_FASTLIVO2与高斯建图.md
│   └── 02_前沿论文分析_2026.md
└── README.md
```

---

## 六、许可

- 本项目代码：MIT
- three.js r144：MIT
- 3DGS 官方实现（graphdeco-inria）：见上游仓库许可
- 4DGaussians（hustvl）：见上游仓库许可
- 引用数据集时请同时引用原始论文

---

## 七、下一步（从演示到算法实验）

1. 下载公开 bag（M2DGR / FAST-LIVO2 数据集），跑通 FAST-LIVO2 ROS2，输出轨迹
2. 用 `evo` 算 ATE/RPE → 补上当前最大缺口
3. 把轨迹喂给 3DGS 建图，激光点深度监督，测 PSNR/Chamfer
4. Jetson Orin NX 上量化部署 + 实时因子评测
5. 全部通过后再上 Go2 真机
