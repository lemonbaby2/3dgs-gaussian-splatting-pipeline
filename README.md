# 3D Gaussian Splatting Pipeline · WSL2 + RTX 50 (sm_120)

从零复现 **3D Gaussian Splatting (3DGS)** 的完整可运行管线：数据下载 → COLMAP 场景加载 → 训练 → 沿真实相机轨迹渲染长视频。

在本机 **RTX 5060 Ti 16G（Blackwell / sm_120）** + WSL2 环境下实测跑通，产出室内、户外两类场景的 3D 点云还原可视化 MP4。

> 面向 RTX 50 系新架构：PyTorch 与 gsplat 需按 `sm_120` 从源码编译，官方 wheel 默认不含该架构，直接安装会报 `no kernel image is available for execution`。

---

## 成果一览

| 场景 | 类型 | 数据 | 训练步数 | Test PSNR | 成品 |
|---|---|---|---|---|---|
| `garden` | 户外花园 | Mip-NeRF360，185 张 | 5000 | **26.52 dB** | 5 min / 1088×704 / 24fps |
| `room` | 室内客厅 | Mip-NeRF360，311 张 | 4000 | **24.49 dB** | 3 min / 1088×704 / 24fps |

渲染吞吐（RTX 5060 Ti，778×518，过滤后 74.6 万高斯）：**约 146 fps**，3 分钟 4320 帧约 30 秒渲完，压缩为收尾主要耗时。

---

## 环境要求

| 组件 | 版本 | 说明 |
|---|---|---|
| GPU | RTX 5060 Ti 16G | sm_120 / Blackwell；RTX 40 系为 sm_89 |
| OS | WSL2 Ubuntu 22.04 | Windows 11 |
| CUDA | 12.8 | `/usr/local/cuda-12.8` |
| PyTorch | 2.7.1+cu128 | 需支持 sm_120 |
| gsplat | 1.5.3 | **源码编译**，`TORCH_CUDA_ARCH_LIST=12.0` |
| Python | 3.10 | venv |

关键环境变量（每次运行前）：

```bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export TORCH_CUDA_ARCH_LIST="12.0"
```

> 若机器有双卡（如 RTX 4060 + RTX 5060 Ti），**所有命令必须显式 `--device cuda:1`**。gsplat 只为 sm_120 编译，落到 sm_89 会报 `no kernel image`。

---

## 快速开始

```bash
# 0) 准备工作目录
export GS3D_ROOT=/home/lizp/gs3d        # 按需修改；脚本内默认使用该路径
mkdir -p $GS3D_ROOT/{data,results}

# 1) 环境（按顺序执行）
bash scripts/setup_wsl.sh
bash scripts/install_torch3.sh
bash scripts/install_nv.sh
bash scripts/build_gsplat.sh
bash scripts/smoke_gsplat.sh            # 验证 gsplat 可用

# 2) 数据（HF 镜像，多线程 + 断点续传）
python scripts/download_garden.py       # -> data/garden
python scripts/fill_missing.py          # 补漏
python scripts/download_room.py         # -> data/room

# 3) 训练（P0 修复版参数）
bash scripts/train_room_v2.sh           # 室内，约 2 分钟 / 4000 步

# 4) 择优 + 渲染
bash scripts/eval_room.sh $GS3D_ROOT/results/room_v2   # 多 ckpt test PSNR 排序
bash scripts/render_room_5min.sh room_v2 ckpt_4000.ply # 出片 + 720p 压缩
```

---

## 目录结构

所有脚本平铺在 `scripts/`，按用途分类如下（脚本内使用绝对路径，移动目录会失效）。

### 环境安装

| 脚本 | 作用 |
|---|---|
| `setup_wsl.sh` | WSL2 基础环境与目录初始化 |
| `install_torch3.sh` | PyTorch 2.7.1+cu128（SJTU 镜像 + 逐包安装 nvidia 依赖） |
| `install_nv.sh` | 补齐 CUDA 运行时依赖 |
| `fix_cudnn.sh` | cuDNN 修复 |
| `build_gsplat.sh` | gsplat 1.5.3 源码编译（`TORCH_CUDA_ARCH_LIST=12.0`） |
| `smoke_gsplat.sh` | 最小可用性验证 |

### 数据获取

| 脚本 | 作用 |
|---|---|
| `download_garden.py` | Mip-NeRF360 `garden`（HF 镜像，10 线程） |
| `download_room.py` | Mip-NeRF360 `room`（HF 镜像，10 线程） |
| `fill_missing.py` | 首轮下载常缺 5–10 张，按名单补齐 |
| `probe_data.sh` / `probe_data2.sh` | 数据源连通性探测 |

### 训练

| 脚本 | 作用 |
|---|---|
| `train_garden.py` | 核心训练脚本（复刻 `DefaultStrategy`：densify / prune / opacity reset / SH 渐进） |
| `train_room.sh` | room v1（带 opacity reset，用于对照） |
| `train_room_v2.sh` | room v2（关闭 reset + 提前停加密，**推荐**） |
| `run_p0full.sh` / `run_p0probe.sh` | garden P0 完整 / 探针训练 |
| `run_full.sh` / `run_test.sh` / `run_speed.sh` | 历史训练入口 |

### 渲染

| 脚本 | 作用 |
|---|---|
| `render_video.py` | 长视频渲染：沿 COLMAP 真实位姿插值（位置 Catmull-Rom + 旋转 Slerp），直推 ffmpeg 无中间帧 |
| `render_video_smooth.py` | 增强版：相机重排序（TSP 2-opt / 角度）/ 线性插值 / 在线防纯色 / 低纹理相机筛选 |
| `render_still.py` | 8 视角拼图，快速目视质检 |
| `render_room_5min.sh` | room 视频渲染 + 720p 压缩 + 落盘 |
| `render_both.sh` | 室内 + 户外两段批量渲染 |
| `render_5min.sh` / `render_p0_5min.sh` / `render_final.sh` | garden 各阶段出片 |

### 评估与诊断

| 脚本 | 作用 |
|---|---|
| `eval_room.py` | **多 ckpt 在固定 test 视角上计算平均 PSNR，客观择优** |
| `filter_cams.py` | 逐相机位姿渲染，按帧 std / alpha 覆盖率筛掉低纹理相机 |
| `diag_traj.py` | 相机序列连续性诊断（相邻位置距离 / 旋转角差 / 突跳检测） |
| `diag_tsp.py` | 对比原始 / 角度 / TSP 三种重排的平滑度 |
| `diag_axis.py` / `diag_proj.py` / `diag_render.py` / `diag_vm.py` | 投影几何、viewmat 约定、上方向判定等专项诊断 |

---

## 踩过的坑（最有价值的部分）

### 1. gsplat 的 `rasterization()` 必须传激活后的值

这是全黑 / 透明浮尘的头号原因：

```python
rgb, alpha, _ = rasterization(
    means=params["means"],
    quats=F.normalize(params["quats"]),      # 必须归一化
    scales=torch.exp(params["scales"]),      # 必须 exp
    opacities=torch.sigmoid(params["opacities"]),  # 必须 sigmoid
    colors=torch.cat([params["sh0"], params["shN"]], dim=1),
    ...
)
```

### 2. `means` 学习率要匹配坐标归一化尺度

官方 `means_lr = 1.6e-4 * scene_scale` 作用于**未归一化坐标**。若把点云归一化到 ~1.1 半径，等效学习率应为 `1.6e-4 × 1.1`。

误用 `1.6e-3 × 1.1`（大 10 倍）→ 高斯爆炸到 4.8M、PSNR 一路衰减。修正后同场景 PSNR 从 18.3 → 25+。

### 3. 必须随机采样视角，不能顺序遍历

`train[step % len(train)]` 是顺序遍历。Mip-NeRF360 的图像按采集顺序排列，相邻 step 看到几乎相同视角，梯度高度相关 → densification 反复在同一区域加高斯。

正确做法是每轮 `torch.randperm` 打乱。

### 4. 室内小场景应关闭 opacity reset

`DefaultStrategy(reset_every=3000)` 在户外场景有效，但室内小场景高斯数少、收敛快，reset 带来的冲击大于收益：

| 版本 | 配置 | 最优 PSNR |
|---|---|---|
| v1 | `reset_every=3000` | 22.87 dB（3000 步后从 30.89 暴跌到 5.02） |
| v2 | `reset_every=100000` + `refine_stop_iter=3000` | **24.49 dB** |

### 5. ckpt 择优必须用固定 test 视角评估

训练日志里的瞬时 PSNR 是**单张训练视角**的值，波动极大（同一模型可从 30.89 跳到 5.02）。判断模型好坏只能在固定 test 集上算平均 PSNR。

`eval_room.py` 就是为此而写：39 个 test 视角 × 全部 ckpt，输出排序。

### 6. 视频轨迹必须贴着真实相机位姿

3DGS 只在训练视角附近可靠，**偏离即崩**（拉丝、浮尘、全黑）。验证过的做法：

- 位置：闭合 Catmull-Rom 沿 COLMAP 的 `c2w`
- 旋转：闭合 Slerp，参数与位置严格配对
- 不要自己造航拍轨迹（用 PCA 猜上方向、世界 z 轴俯视都会翻车）

### 7. 室内手持数据集的固有限制

`room` 场景是手持贴身拍摄，相机轨迹存在 **6 处旋转突跳（最大 172°）**，且大量相机紧贴沙发/墙面。

实测结论：原始 272 个相机位姿单独渲染全部正常，但只要在两个位姿之间平滑插值，中间帧就会穿进物体内部产生纯色帧。**这是数据采集方式决定的，换轨迹参数治不了**。

`render_video_smooth.py` 提供了 TSP 重排、剔除突跳相机、在线防纯色等工具，可缓解；要彻底解决应改用摆拍式环绕数据集（Deep Blending `playroom`、Mip-NeRF360 `counter` / `bonsai`）。

### 8. WSL 下的网络问题

- GitHub 直连不通：用 `hf-mirror.com` 拉数据集，`gh-proxy.com` 拉源码
- PyTorch wheel 走 SJTU 镜像，nvidia 依赖逐包安装更稳
- Git Bash 调用 WSL 且脚本路径含 `/mnt/d` 时，必须加 `MSYS_NO_PATHCONV=1`，否则路径被错误转换

---

## 数据来源

| 数据集 | 来源 |
|---|---|
| Mip-NeRF360 | HF `alexmkwizu/gaussian_training_datasets`（COLMAP 格式，含 `room` / `garden` 等 7 个场景） |
| Mip-NeRF360（备选） | HF `mileleap/mipnerf360`（仅 garden） |

数据集版权归原作者，使用时请引用 Mip-NeRF360 原论文。

---

## 致谢

- [3D Gaussian Splatting](https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/) — Kerbl et al., SIGGRAPH 2023
- [gsplat](https://github.com/nerfstudio-project/gsplat) — nerfstudio-project
- [Mip-NeRF 360](https://jonbarron.info/mipnerf360/) — Barron et al., CVPR 2022

---

## License

MIT（仅覆盖本仓库脚本与文档）
