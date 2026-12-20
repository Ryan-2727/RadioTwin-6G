# 研究 V3.0 双案例复算

同一个实验命令运行 West Oakland 历史地图和项目自带的程序化路口。两个案例共用配置读取、配对采样、OFDM 感知、统计、JSON 导出和工作台 **Offline** 回读。场景模块负责读取几何、确定静止目标和遮挡、提供 3 GHz 逐径 CIR。工作台版本为 v7.0。

| 场景 | 输入配置 | 建模来源 | 联合结果 |
| --- | --- | --- | --- |
| West Oakland | [joint.json](../examples/west-oakland/joint.json) | [OpenStreetMap 历史地图片段及 ODbL 许可](../examples/west-oakland/README.md) | [既有 V2.0 归档](research-v2.0-road-joint.json) |
| 程序化路口 | [urban-eastbound-joint.json](../examples/urban-eastbound-joint.json) | [仓库几何](../shared/scenes/urbanGeometry.json)与[东向车道](../shared/scenes/trafficRoute.json)，随[项目许可证](../LICENSE)分发 | [联合结果](research-v3.0-urban-joint.json)和[逐径部署记录](research-v3.0-urban-deployment.json) |

## 控制变量

- 每个场景独立比较两处单站位置，通信发射功率固定为 30 dBm。程序化路口的 A/B 站为 `(−7, 35, 13)` m 与 `(−7, −35, 13)` m，静止目标为 `(4, 7, 2)` m。ENU 分别代表东、北、上。车辆沿既有东向路线以 10 m/s 行驶，6 m 采样间隔产生 23 个位置和 13.2 s 轨迹。West Oakland 沿用 [研究 V2.0 定义](research-v2.0-road-joint.md)。
- 两例均使用 Sionna RT 的直射及一次镜面反射，RT 种子为 42，每源 32,768 个路径样本。通信功率由 `P_rx = P_tx · Σ|a_l|²` 得到，计算在线性域求和。噪声由 20 MHz 通带、290 K 温度和 7 dB 噪声系数确定。SNR 低于 5 dB 或无建模路径时判为中断。累计中断时长按每个采样的状态持续至下一采样时刻求和。
- 24 GHz 感知采用解析单站点目标模型，`τ = 2R/c`，回波功率相对参考距离按 `R⁻⁴` 衰减，径向速度为正表示接近。每个采样内两个站共用同一 BPSK 栅格和噪声，配置种子为 20261203。按各轴一格内的误差配对 CA-CFAR 候选，遮挡目标计入全轨迹统计。材料、固定反射截面和离散采样影响结果，命中点 MAE 按各自的命中子集计算。

## 从新环境运行

在仓库根目录用 Python 3.11 建环境。CPU 入口读取归档的真实 CUDA CIR，再运行感知和指标计算。`--deployment` 可以指定同一场景、匹配站位的其他逐径记录。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
New-Item -ItemType Directory -Force review-output | Out-Null
.\.venv\Scripts\python.exe -m backend.verify_road_joint --config examples/west-oakland/joint.json --output review-output/oakland.json
.\.venv\Scripts\python.exe -m backend.verify_road_joint --config examples/urban-eastbound-joint.json --output review-output/urban.json
.\.venv\Scripts\python.exe -I tools/review_research_result.py review-output/oakland.json docs/research-v1.4-deployment.json
.\.venv\Scripts\python.exe -I tools/review_research_result.py review-output/urban.json docs/research-v3.0-urban-deployment.json
```

实际 CUDA 求解使用已有 RT 环境，或在项目内安装 `backend/requirements-rt.txt`。在相同命令上添加 `--trace-output`，同时导出供独立复算的部署记录。若在程序化案例中修改站位，需使用对应配置重新追踪。

```powershell
.\.venv-rt\Scripts\python.exe -m backend.verify_road_joint --config examples/west-oakland/joint.json --trace-output review-output/oakland-rt.json --output review-output/oakland-from-rt.json
.\.venv-rt\Scripts\python.exe -m backend.verify_road_joint --config examples/urban-eastbound-joint.json --trace-output review-output/urban-rt.json --output review-output/urban-from-rt.json
.\.venv\Scripts\python.exe -I tools/review_research_result.py review-output/oakland-from-rt.json review-output/oakland-rt.json
.\.venv\Scripts\python.exe -I tools/review_research_result.py review-output/urban-from-rt.json review-output/urban-rt.json
```

用 Node.js 24 在 `frontend` 执行 `npm ci` 和 `npm run dev`。打开 `http://127.0.0.1:5173/?mode=offline`，待工作台加载后断网，分别打开两份联合结果。核对场景来源、覆盖、累计中断和目标检出。用滑块对照导出中的时刻、坐标、距离与径向速度。已有的覆盖扫描和 West Oakland V2.0 JSON 仍可使用此入口。

## 本地结果

| 场景 | 覆盖 A → B | 累计中断 A → B | 总检出 A → B | 距离 MAE A → B | 径向速度 MAE A → B |
| --- | --- | --- | --- | --- | --- |
| West Oakland | 31/38 → 38/38 | 1.608 → 0 s | 50/76 → 72/76 | 2.248 → 2.625 m | 0.158 → 0.152 m/s |
| 程序化路口 | 14/23 → 17/23 | 4.8 → 3.0 s | 25/46 → 32/46 | 2.916 → 3.225 m | 0.204 → 0.274 m/s |

程序化路口的覆盖和全轨迹检出分别增加 13.04 和 15.22 个百分点，满足配置的开发案例判据。两个命中子集的距离和速度 MAE 都上升。这两条轨迹的结果适用于所列站位和仿真设定。

本地 CUDA 为 Windows 11、RTX 4060 Laptop GPU（驱动 610.88）、Python 3.11.8、NumPy 2.4.6、Sionna RT 2.2.1、Mitsuba 3.9.1 和 Dr.Jit 1.5.0，使用 `cuda_ad_mono_polarized`。程序化路口的 46 个站位与采样配对中，几何直射状态与 CUDA 路径一致。95 条路径按路径长度除以光速复验，最大绝对时延偏差为 0.000043 ns。相同环境下 West Oakland 的部署和联合结果与历史归档逐字节一致。

| 程序化路口记录 | SHA-256 |
| --- | --- |
| 逐径部署 | `7e3ec5ace94850c7bb59542dae48db586a97337add38c14cf684e92b035956a0` |
| 联合结果 | `c3d23a84f4e6f16d72661e9457ad6f6a4f2876219d02a2c0464f2f6f7ad989de` |

复核者需保存配置及输出文件的哈希、实际后端、主要指标、离线回读截图和差异说明。跨系统或硬件先核对逐点覆盖、命中和路径时延，记录换行或浮点差异对结论的影响。研究 V3.0 的独立复核及负责人验收待完成。
