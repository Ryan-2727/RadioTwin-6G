# RadioTwin-6G 工作台操作指南

[主要研究结果](core-results.md) · [v1.0 运行录像](radiotwin-v1.0-demo.mp4) · [3D OSM 走廊截图](workstation-v7.0-offline-osm-3d.png)

## 三分钟实验演示

| 时间 | 操作 | 预期观察 |
| --- | --- | --- |
| 0:00–0:25 | 打开 **Free space**，将 TX 功率上调 10 dB，观察结果再点 **Reset scene**。 | 自由空间接收功率增加 10 dB，距离与单程时延保持一致。该模型忽略建筑遮挡。 |
| 0:25–1:05 | 在 CUDA 环境切换 **Traffic**，选择 **Trace route**，对比 X = 18 m 与 X = 24 m。 | 默认配置下直射被遮挡，首达时延增加 96.73 ns，非相干功率下降 12.22 dB。无 CUDA 时可查看 [历史轨迹数值记录](traffic-v0.4-verification.json) 或 [运行录像](radiotwin-v1.0-demo.mp4)。 |
| 1:05–1:50 | 切换 **ISAC → Road sensing**，选择 **Compare clutter conditions**，分别查看 X = 18 m 与 X = −6 m。 | 对照无杂波、静态杂波和零多普勒抑制后的谱图。v6.0 归档的 32 种子统计显示 X = 18 m 的运动目标检出恢复至 31/32，X = −6 m 的近零径向速度目标则从 32/32 降至 0/32。单次界面运行展示一个配置。 |
| 1:50–2:35 | 切换 **Offline**，载入 [Bern 联合结果](research-v4.0-bern-joint.json) 与 [地图](../examples/research-v4.0/bern/map.json)，切换 2D/3D 视图并拖动采样滑块。 | 对照 A/B 站的覆盖（10/37 → 37/37）、建筑轮廓及各采样点的 LoS/遮挡状态。 |
| 2:35–3:00 | 查看 [主要研究结果](core-results.md) 及 [高动态实验](research-v10.3-high-mobility-integration.md)。 | 比较 Zürich 与 Martigny 的站位结果、高速 ICI 及固定双径模型的误锁风险。 |

## 断网回读

1. 按 [快速启动](../README.md#quick-start) 安装前端依赖，在 `frontend` 执行 `npm.cmd run build`。
2. 静态预览只需要本地 Node.js 和浏览器：
   ```powershell
   cd frontend
   npm.cmd run preview
   ```
3. 浏览器打开 `http://127.0.0.1:4173/?mode=offline`，按需导入：
   - OSM 走廊联合仿真结果：[docs/research-v4.0-bern-joint.json](research-v4.0-bern-joint.json) + 地图 [examples/research-v4.0/bern/map.json](../examples/research-v4.0/bern/map.json)
   - V3.0 双案例：[docs/research-v2.0-road-joint.json](research-v2.0-road-joint.json)、[docs/research-v3.0-urban-joint.json](research-v3.0-urban-joint.json)
   - 旧扫频记录：[docs/experiments/frequency.json](experiments/frequency.json)
4. 历史画面见 [OSM 走廊](workstation-v7.0-offline-osm-3d.png)、[道路感知](workstation-v6.0-road.png) 和 [传播工作台录像](radiotwin-v1.0-demo.mp4)。

## 场景交互与实验操作

- 鼠标左键拖动旋转、右键平移、滚轮缩放。触摸屏支持单指旋转、双指缩放和平移；聚焦画布后可通过方向键平移、`+` / `-` 缩放。视口按钮可选择顶视、透视、地面网格及重新取景。
- 在列表或画布选择 TX-01/RX-01，编辑 X、Y、Z 后选择 **Apply position**；频率单位为 GHz，功率单位为 dBm。
- **Ray tracing** 选择 TX 天线后运行 **Trace paths**。修改参数需重新求解。**Download JSON** 保存输入、路径、CIR、覆盖和求解器信息。
- **Traffic** 选择 **Trace route** 后可播放或拖动采样滑块，联动显示车辆位置、路径、曲线和样本表。
- **Experiments** 可运行 2–12 点载频或 TX 高度扫描。使用 **Load configuration** 导入 [扫频配置](../examples/frequency-sweep-config.json)，运行 **Run scan**，与 [归档结果](experiments/frequency.json) 对照；可保存配置、取消扫描或导出 JSON/CSV。
- **ISAC** 单目标实验提供距离–多普勒谱及真值、估计误差、FFT 栅格间距。**Joint OFDM** 可调整最多四个目标、窗函数、CFAR、调制和接收处理；**Road sensing** 支持解析静态散射或 CUDA RT 静态路径。谱图可用鼠标或方向键查看栅格、调整色阶与导出 PNG。
- **Reset scene** 恢复初始节点、射频参数、相机及网格状态。

## CUDA regression

已安装 RT 环境时，从仓库根目录执行数值回归与浏览器测试：

```powershell
.\.venv-rt\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv-rt\Scripts\python.exe -m backend.verify_rt
.\.venv-rt\Scripts\python.exe -m backend.verify_traffic
.\.venv-rt\Scripts\python.exe -m backend.verify_experiments
$env:RADIO_PYTHON = (Resolve-Path .venv-rt/Scripts/python.exe).Path
$env:RADIO_TEST_RT = '1'
cd frontend
npm.cmd run build
npm.cmd test
```

若未安装 Playwright Chromium，先执行 `npx.cmd playwright install chromium`；Windows 本机 Chrome 可通过 `$env:RADIO_BROWSER_CHANNEL = 'chrome'` 选择。回到 CPU 回归前应清除 `RADIO_TEST_RT` 和 `RADIO_PYTHON` 环境变量。
