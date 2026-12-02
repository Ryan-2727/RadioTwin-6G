# RadioTwin-6G 1.0 演示

[软件实录 MP4](radiotwin-v1.0-demo.mp4) · [核心结果一页说明](core-results.md)

## 三分钟面试演示

| 时间 | 操作 | 讲解 |
| --- | --- | --- |
| 0:00–0:30 | 打开 3D 场景，切换透视和俯视，指出 TX 与 RX。 | 为什么固定路口几何可以用来比较不同部署参数。说明 X 东、Y 北、Z 向上及米制坐标。 |
| 0:30–1:05 | 在 **Free space** 调高 TX 功率 10 dB，查看接收功率读数，再点 **Reset scene**。 | 解释 Friis 自由空间基线。增大发射功率 10 dB 时接收功率也增加 10 dB，距离和单程时延保持原值。 |
| 1:05–1:55 | 在 **Traffic** 运行默认轨迹，比较样本 15 和 16。 | 展示直射转为仅反射，读取首达时延变化 +96.73 ns 与功率变化 −12.22 dB。说明车速用于将采样距离换算为时刻，传播是准静态求解。 |
| 1:55–2:35 | 在 **Experiments** 加载示例配置并扫频。也可以直接在 **Offline** 打开对应结果。 | 固定几何时，3 到 6 GHz 的非相干路径功率下降 6.02 dB，首达相同。指出配置、求解器和原始记录可追溯。 |
| 2:35–3:00 | 展示 **Precomputed** 状态与 [结果说明](core-results.md)。 | 概括浏览器工作台、场景与 Sionna RT 的衔接。说明程序使用理想化几何，只追踪直射和一次反射，ISAC 需独立验收。 |

## 离线备用

现场前安装依赖并在 `frontend` 执行 `npm run build`。断网后启动 `npm run preview`，打开 `http://127.0.0.1:4173/?mode=offline`，从磁盘选择 [频率结果](experiments/frequency.json) 或 [高度结果](experiments/height.json)。复核工作区在本地浏览器解析 JSON 并显示 **Precomputed**。两份结果均来自 CUDA 射线追踪，运行时无需 Python、GPU 或网络连接。

无需运行现场计算时，也可以播放仓库内录屏，结合 [23 点原始轨迹](traffic-v0.4-verification.json) 讲解遮挡案例。建议现场前确认背景进程未占用端口 4173。
