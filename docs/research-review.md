# RadioTwin-6G 长期路线阶段复核指南

本包提交研究路线 V1.1–V2.0 的本地证据，供未参与实现的复核者检查。软件运行版本为 6.0.0，包基于提交 `319ebdfc8b5c5938625609b4d50f2d1a0533e5fe` 加入本次本地研究改动。附件路线图第 11–13 节随包保存在 `reference/long-term-plan.md`，原文件 SHA-256 为 `ec0f1e8be6158a0e667347d8a564b6d03d8c5775a80c48c5dbbce1ede98ad580`。文件级 SHA-256 见包根目录 `SHA256SUMS.txt`。

## 先复算开发路段

解压后在包含 `backend` 的目录执行以下命令。第一条指标命令只需 Python 标准库。它从归档的逐径复数 CIR、原始候选和真值重算 SNR、覆盖、感知命中及 MAE，同时输出一个指定频偏下的复数信道值。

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

使用 Node.js 24，在 `frontend` 运行 `npm.cmd ci` 和 `npm.cmd run dev`，打开 `http://127.0.0.1:5173/?mode=offline`，选择 `docs/research-v2.0-road-joint.json`。核对覆盖计数、目标命中与末尾样本。旧版本的覆盖扫描 JSON 仍使用同一入口。地图预览位于 `frontend/public/research/west-oakland-v1.2.svg`。

## 阶段证据

| 研究阶段 | 随包记录 |
| --- | --- |
| V1.1 RT 基线 | [覆盖采样、求解器容差、冷启动及五次热运行](research-v1.1-rt-baseline.md) |
| V1.2 真实地图 | [West Oakland 投影、地图许可及 LoS/NLoS](research-v1.2-west-oakland.md) |
| V1.3 动态传播 | [程序化道路的单程 Doppler、遮挡快照与短窗 CIR](research-v1.3-motion.md) |
| V1.4 部署 | [单站与双站的同频干扰阴性结果](research-v1.4-deployment.md) |
| V1.5 阵列 | [2×2 复数信道、显式阵元和离线波束对照](research-v1.5-arrays.md) |
| V1.6 感知 | [双目标分离与近邻合峰](research-v1.6-sensing.md) |
| V2.0 联合对照 | [同一历史地图、轨迹和时刻上的通信与感知](research-v2.0-road-joint.md) |

## 请复核者记录

- 角色、复核日期、是否参加过核心实现、操作系统和硬件、Python/Node/Sionna 版本及实际后端。
- 输出文件和哈希、执行命令、覆盖和检测结果、逐径时延与档案的比较、非确定性差异及影响、遇到的问题和所需帮助。
- 结论适用的地图、载频、单径或反射设置、数据许可和模型假设。West Oakland 输入为 OpenStreetMap 历史数据，原始建筑高度和业务测量未经现场校准。 [输入及许可](../examples/west-oakland/README.md)

## 通往 V10.0 的待验收条件

V3.0 需要第二案例共用实验入口及独立复核。V4.0–V6.0 需要更多有可追溯许可的道路、按整场景留出以及独立复算。V7.0 需要冻结策略、候选和判据后再取得新评价输入。当前标准库工具已对开发样例做本地预验，V8.0 还需复核正式 V7.0 记录。V9.0 需要外部团队独立提出并完成实验，V9.1 需要接手人实际演练升级与回退。V10.0 需审查上述记录并由项目负责人确认。现场、硬件及 AI 分支以附件列明的条件启动。
