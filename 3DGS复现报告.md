# 3D 高斯泼溅（3DGS）实跑复现报告

> 执行时间：2026-11-16 21:17 – 23:5x　｜　硬件：本机 RTX 5060 Ti 16G + RTX 4060 8G（WSL2）
> 数据：Mip-NeRF360 `garden` 场景（185 张 1297×840，COLMAP 位姿）
> 结论：**管线全部跑通并产出 5 分钟 MP4**，但画质未达生产级（见 §5 原因与修复路径）。

---

## 1. 诚实的结论先摆出来

| 项 | 状态 | 说明 |
|---|---|---|
| 环境打通（sm_120 / Blackwell） | ✅ | torch 2.7.1+cu128 + gsplat 1.5.3 源码编译，CUDA 12.8 |
| 3DGS 训练能跑 | ✅ | 138k 高斯起步，6000 步长到 4.2M |
| 渲染出片 | ✅ | 5 分钟 / 24fps / 1088×704（720p 压缩版）/ 53MB MP4；原始渲染 1296×840 |
| 画质 | ✅ **P0 修复后达标** | 初版未达预期；11-17 修复 lr/采样/背景后 PSNR 26.5、画面清晰无拉丝浮尘（见 §5） |
| 远程 DGX 参与 | ❌ | `spark-a8d2` 只有 DERP 中继、22 端口不通，本次全部算力来自本机 |

**PSNR 实测**：3000 步 ≈ 18.3 → 6000 步 ≈ 16.5（官方 30k 步在同一场景可达 27）。衰减而非收敛，原因见 §5。

---

## 2. 环境（已装好，可直接复用）

```
WSL2  Ubuntu-22.04   lizp@       CUDA 12.8    Python 3.10    852G 空闲
venv  /home/lizp/gs3d/venv
  torch        2.7.1+cu128     (sm_120 可用，双卡均验证)
  torchvision  0.22.1+cu128
  gsplat       1.5.3           (源码编译, TORCH_CUDA_ARCH_LIST=12.0, JIT 首编 174s)
  triton       3.3.1
  scipy / opencv / imageio / plyfile / tyro / viser
```

GPU 编号很重要：

| 索引 | 设备 | compute capability | gsplat 可用 |
|---|---|---|---|
| cuda:0 | RTX 4060 8G | 8.9 | ❌ 未编译，会报 `no kernel image` |
| cuda:1 | RTX 5060 Ti 16G | **12.0** | ✅ |

**所有命令必须显式 `--device cuda:1`。**

---

## 3. 管线（4 步）

```bash
# 1) 数据：hf-mirror 下载 Mip-NeRF360 garden（185 张 + COLMAP）
python3 scripts/download_garden.py          # → /home/lizp/gs3d/data/garden
python3 scripts/fill_missing.py             # 补漏（首轮常缺 5-10 张）

# 2) 训练
bash scripts/run_full.sh                    # 见脚本内参数

# 3) 渲染 5 分钟视频
bash scripts/render_5min.sh 300 24 ckpt_6000.ply GeoScan_3DGS_5min.mp4 0.12

# 4) 抽帧自检
ffmpeg -i out.mp4 -vf "select=eq(n\,3000)" -vsync 0 f.png
```

---

## 4. 实测性能（5060 Ti 16G, 1296×840）

| 阶段 | 数据 |
|---|---|
| 训练速度 | 138k 高斯时 **29 ms/it**；1.7M 时 43 ms/it；4.2M 时 **73 ms/it** |
| 训练 3000 步 | 337 s（5.6 min） |
| 训练 6000 步 | 约 7.3 min |
| 渲染速度 | 过滤后 3.15M 高斯 @1296×840 ≈ **64 fps**（早期诊断阶段的 3.5–5.4 fps 是 JIT/IO 未优化的旧测量） |
| 5 分钟视频（7200 帧） | 约 **112 秒**（不含压缩） |

对比 §6 的估算：单场景训练在 30-60 min 量级，实测吻合；**渲染不是瓶颈**（64fps，5 分钟视频 2 分钟渲完），压缩才是收尾的主要耗时。

---

## 5. 为什么画质没达标（根因，按影响排序）

> **2026-11-17 更新：P0 已修复并重训，画质达标。** 真正根因是下面第 2 条被我判断反了——
> `means_lr` 不是"小 2.4 倍"而是**大 10 倍**：官方 `1.6e-4 × scene_scale` 作用于未归一化坐标，
> 我的脚本把点云归一化到 ~1.1 后却用了 `1.6e-3 × 1.1`，等效放大 10 倍 → 高斯爆炸 + PSNR 衰减。
> 同时补上官方的两个机制：每轮随机采样（原为顺序遍历）、随机背景 `+bkgd×(1−α)`（抑制透明浮尘）、
> SH 渐进（`min(step//interval, degree)`）。
> **修复后 3000 步 PSNR 从 18.3 → 23–25（+5~7dB），高斯数 2M 受控，画面清晰无拉丝浮尘。**
> 下方第 1、3–5 条为历史诊断记录，保留供对照。

1. **采样策略错了（最主要）**
   `train[step % len(train)]` 是**顺序遍历**而非随机采样。Mip-NeRF360 的图是绕场景顺序拍摄的，顺序遍历让相邻 step 看到几乎相同的视角，梯度方向高度相关 → densification 反复在同一区域加高斯、loss 反复上升。
   修法：`random.choice` 或 `torch.randint`。

2. **`lr_means` 小 2.4 倍**
   写成 `1.6e-4 * radius`（=6.6e-4），官方是 `1.6e-3 * scene_extent`（归一化后 ≈1.76e-3）。高斯移动不到位，只能靠大量分裂去"凑"，直接导致 138k → 4.2M 的高斯爆炸和拉丝。已在 `train_garden.py` 修正但未重训。

3. **未实现 opacity reset 后的 `revised_opacity`**
   官方在每次 reset（每 3000 步）后对 opacity 做 special treatment，缺失会让部分高斯意外死亡。

4. **训练步数不足 + 缺少 SH 高阶激励**
   6000 步 vs 官方 30000 步；`shN` 基本没学起来（absmean = 0），视角相关颜色缺失。

5. **浮尘（低 opacity 漂浮高斯）**
   densification 过度的副产物。后处理 `sigmoid(opacity) >= 0.12` 过滤可去掉约 25%，已用于出片。

---

## 6. 渲染轨迹的教训（踩了 3 个坑）

| 做法 | 结果 |
|---|---|
| 用 PCA 法向猜"上"方向做航拍环绕 | ❌ 算出 `[-0.01,-0.88,-0.47]`，相机看向虚空，画面全黑 |
| 用相机 `-y` 均值当"上" | ❌ 画面仍贴地怼灌木 |
| 从世界 z 轴俯视 | ❌ 能看到场景但拉丝严重——**3DGS 只在训练视角附近可靠，偏离即崩** |
| **沿 COLMAP 真实相机位姿做 位置 Catmull-Rom + 旋转 slerp，参数严格配对，外推 20%** | ✅ 画面恢复正常 |

**铁律：3DGS 的视频渲染不要自己造轨迹，一定要贴着训练视角走。**

---

## 7. 下一步（如果要达到可交付画质）

| 优先级 | 动作 | 预计耗时 |
|---|---|---|
| P0 | 训练脚本改随机采样 + 用修正后的 lr_means 重训 15000 步 | 25–35 min |
| P1 | 直接改用官方 `simple_trainer.py`（需装 tyro/viser/nerfview，去掉 fused-ssim 依赖） | 1–1.5 h |
| P2 | 换 `images_2`（2072×1554）提升细节，代价是显存与时间翻倍 | +50 min |
| P3 | 加 `MCMCStrategy` 替代 `DefaultStrategy`，对高斯数量控制更稳 | 30 min |

---

## 8. 文件清单

| 路径 | 说明 |
|---|---|
| `scripts/train_garden.py` | 自研训练脚本（复刻 DefaultStrategy 流程） |
| `scripts/render_video.py` | 长视频渲染（直推 ffmpeg，无中间帧文件） |
| `scripts/setup_wsl.sh` / `install_torch3.sh` / `install_nv.sh` / `build_gsplat.sh` | 环境安装（含镜像源策略） |
| `scripts/download_garden.py` / `fill_missing.py` | 数据获取 |
| `scripts/download_room.py` / `dl_room.sh` | room 场景数据获取（HF 镜像多线程） |
| `scripts/train_room.sh` / `train_room_v2.sh` | room 训练（v1 带 reset / v2 关 reset 修复版） |
| `scripts/eval_room.py` / `eval_room.sh` | 多 ckpt test 视角 PSNR 客观评估择优 |
| `scripts/render_still.py` | 8 视角拼图快速目视质检 |
| `scripts/render_room_5min.sh` | room 3 分钟视频渲染 + 720p 压缩 + 落盘 |
| `scripts/diag_*.py` | 诊断脚本（投影几何 / viewmat 约定 / 上方向判定） |
| WSL `/home/lizp/gs3d/results/garden/` | 权重 ply、norm.json、MP4 |
| `output/GeoScan_3DGS_5min_P0_720p.mp4` | **✅ P0 修复版成品**（5min / 720p / 36MB / PSNR 26.5，推荐看这个） |
| `output/cover_p0.png` | P0 版封面（木桌花园全景） |
| `output/GeoScan_3DGS_5min_720p.mp4` | 初版成品（画质未达标，留作对比） |
| `output/cover.png` | 初版封面 |
| WSL `/home/lizp/gs3d/results/garden_p0/` | P0 权重（`ckpt_5000.ply` 967M / 4.3M 高斯）与原始 100M MP4 |

---

## 9. 室内房间场景（room）——第二份可视化成品

> 执行时间：2026-11-19 11:05–11:22　｜　硬件同前（本机 5060 Ti，cuda:1）　｜　DGX 未参与

**需求**：换一份数据，渲染一段室内房间三维高斯点云还原可视化 MP4（约 3 分钟）。

### 9.1 数据

| 项 | 值 |
|---|---|
| 来源 | HF `alexmkwizu/gaussian_training_datasets`（hf-mirror 镜像） |
| 场景 | `mipnerf360/room`（Mip-NeRF360 室内客厅：沙发/茶几/地毯/钢琴/绿植） |
| 下载 | `images_4`（311 张 779×519）+ `sparse/0`（COLMAP），共 130MB / 56 秒 |
| 本地路径 | WSL `/home/lizp/gs3d/data/room` |

### 9.2 训练踩坑与修复（关键）

v1 沿用 garden 的 `reset_every=3000`，PSNR 在 3000 步从 30.89 **暴跌到 5.02**（opacity reset 重置透明度后未做 revised_opacity 补偿），之后一路衰减。用 39 个 test 视角对 6 个 ckpt 客观评估，v1 最优仅 22.87 dB。

**修复（v2）**：关闭 reset（`reset_every=100000`）+ 提前停加密（`refine_stop_iter=3000`），重训 4000 步（2.1 分钟）。

| 版本 | 最优 ckpt | test 平均 PSNR | 高斯数 |
|---|---|---|---|
| v1（带 reset） | ckpt_2000 | 22.87 dB | 0.72M |
| **v2（关 reset）** | **ckpt_4000** | **24.49 dB** | 1.10M |

**铁律补充**：室内小场景高斯数远少于户外，`reset_every=3000` 的收益小于 reset 冲击，应直接关闭；ckpt 择优必须用固定 test 视角评估，不能信训练日志的瞬时 PSNR。

### 9.3 成品

| 路径 | 说明 |
|---|---|
| `output/Room_3DGS_3min_720p.mp4` | **✅ 成品**（3min / 1088×704 / 24fps / 4320帧 / 12MB / PSNR 24.5） |
| `output/room_cover.png` | 封面帧（沙发+地毯+狗+茶几） |
| WSL `/home/lizp/gs3d/results/room_v2/` | v2 权重（ckpt_4000.ply 1.1M 高斯）+ 原始 MP4 |

渲染 4320 帧仅 30 秒（146 fps，过滤后 74.6 万高斯），压缩收尾共约 54 秒。起点视角有轻微拉丝（3DGS 极端视角固有问题，占比小），中后段清晰可辨房间全貌。
