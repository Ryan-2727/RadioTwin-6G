# RadioTwin-6G 道路实验复现指南

本指南说明如何从仓库归档复算研究 V1.1–V10.3 数值、重新计算 CUDA RT 以及通过浏览器查看实验结果。工作台及安装说明见 [README](../README.md)。研究问题、主要结论和适用范围见 [研究方法](research-methodology.md)。

## 完整道路实验复算

从仓库根目录，在已安装 CPU 依赖的 Python 3.11 环境中执行：

```powershell
.\.venv\Scripts\python.exe -m tools.reproduce_road_study artifacts/mapped-road-replay
```

该命令检查归档的文件 SHA-256、OSM 几何重建和留出评分，依次复算四条道路、增强 OFDM、24 GHz 杂波与阵列以及高动态结果，包含随机种子敏感性和已归档的建筑高度 RT 结果复算。离散指标一致性及浮点容差比较由脚本自动检查，输出 `report.json`。归档目录及原始模型出处见 [数据说明](../data/road-benchmarks/README.md)。

## 复算 West Oakland 开发路段

从仓库根目录执行。第一条指标命令只需 Python 标准库。它从归档的逐径复数 CIR、原始候选和真值重算 SNR、覆盖、中断时长、感知命中及 MAE，同时输出一个指定频偏下的复数信道值。如果 `py -3.11` 无法发现本机解释器，可以用明确的 Python 3.11 可执行文件路径运行前两条命令。

```powershell
py -3.11 -I tools/review_research_result.py docs/research-v2.0-road-joint.json docs/research-v1.4-deployment.json
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip check
New-Item -ItemType Directory -Force review-output | Out-Null
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv\Scripts\python.exe -m backend.verify_road_joint --config examples/west-oakland/joint.json --output review-output/road-joint.json
Get-FileHash -Algorithm SHA256 docs/research-v2.0-road-joint.json,review-output/road-joint.json
```

相同的 Windows Python 3.11.8 和 NumPy 2.4.6 复算环境中，输出与归档逐字节一致。覆盖和检出是主要可比结果。站 A 为 31/38 覆盖、50/76 目标命中，站 B 为 38/38、72/76。实际观测范围为一个历史地图路段上的仿真轨迹。

## 从地图重新计算射线追踪

在有支持的 CUDA 环境中执行。当前验证环境为 RTX 4060 Laptop GPU、驱动 610.88、Sionna RT 2.2.1。墙钟时间和全设备显存按各自硬件记录，逐径验证按各阶段的数值容差比较。CPU 可查看真实 CUDA 归档和跑解析部分。

```powershell
py -3.11 -m venv .venv-rt
.\.venv-rt\Scripts\python.exe -m pip install -r backend/requirements-rt.txt
.\.venv-rt\Scripts\python.exe -m backend.verify_rt_baseline --output review-output/rt-baseline.json
.\.venv-rt\Scripts\python.exe -m backend.verify_oakland_map --output review-output/map.json --svg review-output/map.svg
.\.venv-rt\Scripts\python.exe -m backend.verify_traffic_motion --output review-output/motion.json
.\.venv-rt\Scripts\python.exe -m backend.verify_road_deployment --output review-output/deployment.json
.\.venv-rt\Scripts\python.exe -m backend.verify_arrays --output review-output/arrays.json
.\.venv\Scripts\python.exe -m backend.verify_sensing_resolution --output review-output/sensing.json
.\.venv\Scripts\python.exe -m backend.verify_road_joint --config examples/west-oakland/joint.json --deployment review-output/deployment.json --output review-output/road-joint-from-rt.json
py -3.11 -I tools/review_research_result.py review-output/road-joint-from-rt.json review-output/deployment.json
```

## 核对导出和离线回读

使用 Node.js 24，在 `frontend` 执行以下构建和浏览器回归命令。已有 Chrome 时可选择下面的浏览器渠道。

```powershell
npm.cmd ci
npm.cmd run build
$env:RADIO_BROWSER_CHANNEL = 'chrome'
$env:RADIO_TEST_RT = '0'
$env:RADIO_PYTHON = (Resolve-Path ../.venv/Scripts/python.exe).Path
npm.cmd test
```

用 `npm.cmd run dev` 打开 `http://127.0.0.1:5173/?mode=offline`，待页面加载后断网。依次导入 `review-output/road-joint.json` 和 `review-output/road-joint-from-rt.json`（如执行了 CUDA 复算）。核对两站覆盖、目标检出、中断时长及首末采样点的时间、E/N/U 坐标和目标读数。查看网络日志中的 `/api/` 请求数。旧版本的覆盖扫描 JSON 仍使用同一入口。地图预览位于 `frontend/public/research/west-oakland-v1.2.svg`。

## 实验记录

| 研究阶段 | 方法与结果 |
| --- | --- |
| V1.1 RT 基线 | [覆盖采样、求解器容差、冷启动及五次热运行](research-v1.1-rt-baseline.md) |
| V1.2 真实地图 | [West Oakland 投影、地图许可及 LoS/NLoS](research-v1.2-west-oakland.md) |
| V1.3 动态传播 | [程序化道路的单程 Doppler、遮挡快照与短窗 CIR](research-v1.3-motion.md) |
| V1.4 部署 | [单站与双站的同频干扰阴性结果](research-v1.4-deployment.md) |
| V1.5 阵列 | [2×2 复数信道、显式阵元和离线波束对照](research-v1.5-arrays.md) |
| V1.6 感知 | [双目标分离与近邻合峰](research-v1.6-sensing.md) |
| V2.0 联合对照 | [同一历史地图、轨迹和时刻上的通信与感知](research-v2.0-road-joint.md) |

## 后续研究

可在同一求解器上复算 [V3.0 双案例](research-v3.0-two-case.md)、[V3.1 三案例基准](research-v3.1-benchmark.md)、[V4.0–V7.0 跨城留出与前瞻评估](research-v10-candidate.md)、[V10.1 阵列](research-v10.1-road-enhancements.md)、[V10.2 杂波](research-v10.2-clutter-beam-joint.md) 和 [V10.3 高动态模型](research-v10.3-high-mobility-integration.md)。复验应保留输入摘要、软件与硬件环境、指标和差异；实际现场校准、异机 CUDA 及跨组织独立验证仍待完成。
