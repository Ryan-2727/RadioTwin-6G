# 研究 V3.1 固定通感基准候选

同一条 `backend.verify_road_joint` 命令运行 100 m 自由空间基线、程序化路口与 West Oakland 历史地图。三例共用配对采样、OFDM 检测、评分和导出。工作台可断网回读三种联合结果，并标明通信模型与场景来源。

| 固定输入 | 通信 | 几何及来源 | 每站采样数 |
| --- | --- | --- | ---: |
| [自由空间](../examples/research-v3.1/free-space.json) | 3 GHz 解析自由空间 | 开阔空间、合成轨迹，全部视距 | 3 |
| [程序化路口](../examples/urban-eastbound-joint.json) | 3 GHz Sionna RT | 仓库程序化几何与东向车道、混凝土、一次镜面反射 | 23 |
| [West Oakland](../examples/west-oakland/joint.json) | 3 GHz Sionna RT | ODbL 历史地图，建筑和路段处理见[输入及许可](../examples/west-oakland/README.md) | 38 |

各例单站发射功率为 30 dBm，覆盖门槛为 5 dB。固定站 A 为基线，以站 B 作对照。开发案例的判据为覆盖至少提高 5 个百分点，同时全轨迹检出比例下降不超过 5 个百分点。感知使用 24 GHz 解析点目标，256 个符号、128 个子载波、120 kHz 子载波间隔、固定种子 20261203 和 CA-CFAR。完整输入、判据和复算容差见[基准清单](../examples/research-v3.1/benchmark.json)与[V3.0 模型说明](research-v3.0-two-case.md#控制变量)。

## 运行

从仓库根目录执行。CPU 快速检查使用解析自由空间和已有 RT 逐径记录。CUDA 命令从同一配置重建两份 RT 记录，解析用例仍按公式计算。输出目录由命令创建。

```powershell
.\.venv\Scripts\python.exe tools/run_road_benchmark.py artifacts/research-v3.1/cpu
.\.venv-rt\Scripts\python.exe tools/run_road_benchmark.py artifacts/research-v3.1/cuda --retrace --reference artifacts/research-v3.1/cpu
.\.venv-rt\Scripts\python.exe tools/run_road_benchmark.py artifacts/research-v3.1/cuda-repeat --retrace --reference artifacts/research-v3.1/cuda
.\.venv-rt\Scripts\python.exe tools/plot_road_benchmark.py artifacts/research-v3.1/cuda
```

绘图依赖 Matplotlib，本地记录使用 3.11.2。通信图的缺口表示该采样无建模路径。距离–多普勒图选用各场景冻结时刻的站 A，白十字表示可见目标真值，橙十字表示遮挡目标真值。各面板以自身峰值归一化。三例的原始逐径 JSON、联合结果、带坐标的谱图矩阵、输入和输出 SHA-256 及校验结果保存在输出目录及其 `summary.json` 中。浏览器读取联合结果，直接生成的 PNG 可单独查看。

## 本地观测

| 场景 | 覆盖 A → B | 目标检出 A → B | 候选站达到改善判据 |
| --- | --- | --- | --- |
| 自由空间 | 3/3 → 3/3 | 6/6 → 6/6 | 否，覆盖达到上限 |
| 程序化路口 | 14/23 → 17/23 | 25/46 → 32/46 | 是 |
| West Oakland | 31/38 → 38/38 | 50/76 → 72/76 | 是 |

自由空间首个基线采样的单程时延为 333.564095 ns，接收功率为 −51.990208 dBm，分别按 `R/c` 和 `30 − 20 log₁₀(4πRf/c)` 独立核对。运动目标真值为 100 m、−5 m/s，估计为 97.588691 m、−4.684257 m/s，偏差均小于对应 FFT 栅格的半宽。命令对 ENU、长度及载频单位错配给出提示。

本地复算使用 Windows 11、Python 3.11.8、NumPy 2.4.6、RTX 4060 Laptop GPU（驱动 610.88）、Sionna RT 2.2.1、Mitsuba 3.9.1、Dr.Jit 1.5.0 和 `cuda_ad_mono_polarized`。两轮 CUDA 的时延与 SNR 最大差值均为 0，各例计数相同。频域点目标和推演轨迹的结果适用于所设场景。研究 V3.1 候选仍待正式复核和阶段签收。
