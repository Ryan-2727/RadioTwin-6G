# RadioTwin-6G 道路实验复现指南

本指南使用仓库中的 West Oakland 地图、归档逐径数据和研究 V1.1–V2.0 联合仿真，说明 CPU 复算、CUDA 重新求解和浏览器离线回读。当前工作台版本、安装以及其他走廊实验入口见 [README](../README.md) 和 [研究结果概览](core-results.md)。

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

## 复核和签收记录

独立复核者提交下表及对应文件。负责人在收到回执后记录验收结论，双方填写实际日期。各指标的归档参考和适用范围见 [V2.0 联合实验](research-v2.0-road-joint.md)。West Oakland 输入为 OpenStreetMap 历史数据，原始建筑高度和业务测量未经现场校准。 [输入及许可](../examples/west-oakland/README.md)

| 待填写项 | 返回内容 |
| --- | --- |
| 复核人和日期 | 姓名或可追溯标识、角色、日期、是否参加核心实现 |
| 输入和环境 | ZIP 与配置 SHA-256，操作系统、硬件、Python、NumPy、Node、浏览器和所用 RT 后端及版本 |
| 指标复算 | 两站覆盖、累计中断时长、目标检出、距离与径向速度 MAE，附命令、输出及 SHA-256 |
| 实际 CUDA 证据 | 新求解的逐径时延与归档比较，或核验过的既有 CUDA 记录链接；注明复核环境是否实际重跑 |
| 构建和回读 | CPU 回归结果、离线读入的导出文件、检查过的图表及样本、`/api/` 请求数和截图 |
| 差异和复核结论 | 逐项填写通过、失败或未验证，记录差异对结论的影响与所需帮助 |
| 负责人验收 | 负责人及日期、引用的复核回执、通过或退回及理由 |

## 后续研究与复核状态

可在同一求解器上复算 [V3.0 的两案例](research-v3.0-two-case.md)、[V3.1 三案例基准](research-v3.1-benchmark.md) 及 [V4.0–V7.0 跨城留出与前瞻评估](research-v10-candidate.md)。V8.0 CSV 交换、V9.1 本地升级与回退已有归档实验。V10.0 已完成单团队数值与工程技术复验；跨组织独立复核、外部维护接手与异机 CUDA 验证仍待补证。详见 [开发与验证记录](../PROGRESS.md) 和 [独立复核表](research-v10-external-review.md)。

## V2.0 历史分发包

研究 V2.0 曾以独立 ZIP 归档，软件版本为 6.0.0，基于提交 `319ebdfc8b5c5938625609b4d50f2d1a0533e5fe` 加入研究 V1.1–V2.0 改动。文件 `RadioTwin-6G-research-review-V2.0.zip` 的 SHA-256 为 `7eb05a40b99917b89bf6234f258efc7afa51be32d3ec8cf98b6a6543b0b21499`。包内 `reference/long-term-plan.md` 的 SHA-256 为 `ec0f1e8be6158a0e667347d8a564b6d03d8c5775a80c48c5dbbce1ede98ad580`。如持有该归档，可在解压目录执行以下历史文件清单校验：

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file -ErrorAction Stop).Hash -ne $expected) {
        throw "SHA-256 mismatch for $file"
    }
}
```
