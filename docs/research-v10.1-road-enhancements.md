# 研究 V10.1 道路联合实验对照

2026-12-20 在 Windows 11 23H2（22631）上执行。两条走廊使用冻结的 OpenStreetMap 几何与站位，每条为 108 m 的合成轨迹，车速 10 m/s，共 37 个间隔 3 m 的快照。A 为基线站，B 为候选站。CPU 复用研究 V7.0 归档的单站标量通信链路，CUDA 重新追踪同一几何上的阵列链路。地图来源和许可见 [V10.0 候选说明](research-v10-candidate.md)。

## v7.0 处理选项与历史兼容

道路联合实验配置可通过 `processing` 对象启用软件 v7.0 处理选项。对象中省略的字段使用默认值。

| 字段 | 可用值 | 默认值 |
| --- | --- | --- |
| `window` | `rect`、`hann`、`hamming`（距离与多普勒双轴窗） | `rect` |
| `cfar_mode` | `ca`、`os`、`go`、`so` | `ca` |
| `interpolate` | JSON 布尔值 `false`、`true`（检出后峰值插值） | `false` |
| `modulation` | `bpsk`、`qpsk`、`16qam` | `bpsk` |
| `receiver_mode` | `zf`（除以发送符号）、`mf`（乘发送符号的共轭） | `zf` |

完全省略 `processing` 时沿用原处理路径和输出格式，输出中省略 `sensing.processing`。显式传入 `{}` 时逐点数值与旧路径相同，输出会额外记载默认选项。逐字节兼容验证适用于下文列出的 Windows CPU 历史回放。

## CPU 感知处理

`.venv` 使用 Python 3.11.8 和 NumPy 2.4.6。感知模型为 24 GHz 单站点回波、120 kHz 子载波间隔、128 子载波、256 符号和 1/4 循环前缀。车辆与停放点各占一个目标试次。可见目标的往返时延为 $2R/c$、多普勒为 $2v_r/\lambda$（接近为正），复幅度按 $(40\,\mathrm{m}/R)^2$ 缩放。40 m 处的参考回波 SNR 为 0 dB。两组均用 BPSK、ZF，逐点派生种子 `20261203` 对应的数据和复高斯噪声，名义 $P_{\rm fa}=0.001$。

ZF 用 $Y/X$ 恢复信道估计，然后沿子载波做 IFFT、沿符号做归一化 FFT，取模平方。距离与径向速度栅格分别为 $c/(2N\Delta f)=9.759$ m、$\lambda/(2MT_{\rm sym})=2.342$ m/s。增强组在两个维度应用均值归一的周期 Hann 窗，用 40 个训练单元中的第 30 小值作 OS-CFAR 参考。检出后用相邻三点的对数功率拟合抛物线，偏移限制在半格。报告保留原索引，`range_m` 与 `velocity_m_s` 存估计值。匹配在每维一格内按归一化距离选取未占用候选，误差为估计减真值。MAE 只统计命中目标，各组的样本集合可能不同。

| 走廊及站位 | 标量通信覆盖 | 检出 rect+CA → Hann+OS+插值 | 距离 MAE（m） | 速度 MAE（m/s） | 未匹配候选 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Zürich A | 37/37 | 66/74 → 74/74 | 2.254 → 0.143 | 0.256 → 0.030 | 54 → 28 |
| Zürich B | 37/37 | 63/74 → 69/74 | 2.147 → 0.126 | 0.222 → 0.022 | 99 → 29 |
| Martigny A | 37/37 | 66/74 → 74/74 | 2.069 → 0.139 | 0.270 → 0.029 | 46 → 28 |
| Martigny B | 28/37 | 39/74 → 42/74 | 1.734 → 0.126 | 0.110 → 0.014 | 87 → 32 |

通信覆盖来自相同的部署文件。Martigny B 中 29 个遮挡目标试次未生成直达回波。该对照同时改变窗口、CFAR 和峰值估计，表中增益来自三项联用。窗函数令训练单元噪声相关，名义 $P_{\rm fa}$ 不能直接当作实测虚警率，未匹配候选数也采用不同的统计定义。

## CUDA 阵列码本

`.venv-rt` 使用 Python 3.11.8、NumPy 2.4.6、Sionna RT 2.2.1、Mitsuba 3.9.1 和 Dr.Jit 1.5.0。NVIDIA GeForce RTX 4060 Laptop GPU，驱动 610.88，`nvidia-smi` 报告 CUDA UMD 13.3。四次求解均记录 `cuda_ad_mono_polarized`，固定种子 42、每源 32,768 个样本。3 GHz、30 dBm、直达与一次镜面反射，使用合成阵列和绝对时延的 CFR。每端两个各向同性 V 极化阵元，局部 Y 坐标为 $y_t/\lambda=\pm0.25$，0° 宽边沿局部 +X。

ENU 坐标以米为单位，偏航从东向北为正。固定 TX 的宽边指向轨迹中点，RX 的阵元轴平行于当前行进方向，宽边取朝向 TX 所在侧的道路法向，末点沿用末段。三频偏 $k\in\{-10,0,10\}$ MHz 的复矩阵 $H_k$ 保存实部和虚部。码本为 $\{-45,-20,0,20,45\}^\circ$，发射权重 $f_t(\theta)=\exp[-j2\pi(y_t/\lambda)\sin\theta]/\sqrt2$，固定接收权重 $w=[1,1]^T/\sqrt2$。每个波束的接收功率为 $30 + 10\log_{10}(\operatorname{mean}_k |w^H H_k f|^2)$ dBm。以 290 K、20 MHz、7 dB 噪声系数计算噪声约 −93.965 dBm，SNR ≥ 5 dB 计为覆盖。缺链路计入覆盖分母，有共同有限功率的点才进入配对增益中位数。

| 走廊及站位 | TX 航向（rad） | 固定 0° 覆盖 | 最优码本覆盖 | 有效配对 | 中位增益（dB） |
| --- | ---: | ---: | ---: | ---: | ---: |
| Zürich A | −2.14084 | 37/37（100%） | 37/37（100%） | 37 | 0.939 |
| Zürich B | −0.21534 | 31/37（83.78%） | 37/37（100%） | 37 | 7.041 |
| Martigny A | −1.12060 | 37/37（100%） | 37/37（100%） | 37 | 1.751 |
| Martigny B | 0.81027 | 25/37（67.57%） | 28/37（75.68%） | 28 | 0.000 |

码本含 0°，逐点使用已知复信道离线选取功率最大码字。Martigny B 有 9 个缺链路点。感知回波采用几何可见性控制的解析点目标模型，通信阵列采用合成阵元相位，建筑统一使用理想化的 ITU 混凝土材料。模型忽略动态遮挡、波束训练开销和硬件误差，且缺少现场 RF 或雷达测量校准。

## 归档核对

CPU 入口为 `backend.verify_road_joint`，两组回放相同的 `data/road-benchmarks/corridors/<dataset>-deployment.json`。增强配置位于 [arrays](../data/road-benchmarks/arrays/)；设置 `window=hann`、`cfar_mode=os`、`interpolate=true`。CUDA 阵列入口为 `backend.verify_road_arrays`，读取 `examples/research-v4.0/<dataset>/joint.json`，分别选择 `--site baseline` 与 `--site comparison`。阵列为收发两端各两个沿局部 Y 轴布置的线阵阵元，形成 2×2 MIMO 信道。

```powershell
$data = 'data/road-benchmarks'
foreach ($road in 'zurich-west','martigny') {
    .\.venv\Scripts\python.exe -m backend.verify_road_joint `
        --config "$data/arrays/$road-hann-os-config.json" `
        --deployment "$data/corridors/$road-deployment.json" `
        --output "artifacts/research-replay/$road-hann-os.json"
}
```

已保存的 Windows CPU 回放记录覆盖 55 份归档，按 SHA-256 去重后实算的 16/16 份均逐字节一致。本轮核对了记录中 55 份归档的哈希，Ruff 和 32/32 后端单测通过，阵列结果直接引用已保存的 CUDA 输出。

| 场景 | 地图 SHA-256 | CPU 回放部署文件 SHA-256 |
| --- | --- | --- |
| Zürich | `8ef04626996d475516d27d9dae566dc2977ca68592452a648b1c7026a3f9fa37` | `a1467af99f6edc0195531cdd4ad8a34993d27878b89f99ef9cc967c104e55e33` |
| Martigny | `30e5c8e5407d9aaddcd4e331cb3bc4781480f72d628baba3bcd716eb8973952d` | `d6794ad4e3e6ba9b66939bf355c9f9fb9ba3c6cb3eb6c78c20a3887e74c6fc3e` |

下表保留历史 V10.1 归档的文件哈希。Zürich、Martigny 的阵列结果、增强配置和增强结果已收入仓库 [数据归档](../data/road-benchmarks/README.md)；矩形窗基线结果在 `corridors/` 中。历史回放汇总继续保留在原本地归档内。新归档完整校验见 [SHA-256](../data/road-benchmarks/SHA256SUMS.txt)。

| JSON | 文件 SHA-256 |
| --- | --- |
| `historical-replay.json` | `c2d48444d93dda4b225a85ed39d24234a679a8597233deeb49be498e7b0b70f2` |
| `martigny-arrays-baseline.json` | `2b5486e94d6e1daeec5432ed02f3673d1f82b4b93f5efe1a0d4f13881037bfb6` |
| `martigny-arrays-comparison.json` | `5f57fa3acd6e5e0f1d4fdf2c0df1905f9f46eb6d0a53a53b5302363993118959` |
| `martigny-hann-os.json` | `3931d18bb9382cf4ba2a74022b764dd51daee68dd81cad2b35b66de1ba148173` |
| `martigny-rect-ca.json` | `631a79e061f84ff4a02ce380a2550c5291fd1e4c93df97464272b4a8a140cf8b` |
| `west-oakland-array-regression.json` | `5c11b4432749028a41a2bff9c32a61dff6b9d6bebe2a02456297068e593c5983` |
| `zurich-west-arrays-baseline.json` | `9ef92657b6252f44c1f6a92a5cbd33058851f4843fdc2687d2c764ae5fc47a24` |
| `zurich-west-arrays-comparison.json` | `489c15360fa0a47fb59fb8d0ccc94ab6ace8aa4cb9e90e7325639882b87db9ef` |
| `zurich-west-hann-os.json` | `2581327795a00d6c56823b2e6d21fcec1646a71a2751a989f934cf153c2702fa` |
| `zurich-west-rect-ca.json` | `23ac53d3c0bcc481b0259090bce9b4a870674733282f8218228be808f5a656f3` |

West Oakland 阵列回归在自由空间对照中于 25° 取到峰值。合成阵列与显式逐阵元计算的最大幅度差为 0.001834 dB，最大相位差为 0.000919 rad。道路部分 38 点中有 31 个有效配对，中位增益为 0 dB。
