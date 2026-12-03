# RadioTwin-6G 实施计划与技术调研

**中文名称**：面向智能交通与通感一体化的交互式三维无线传播仿真平台

**英文名称**：RadioTwin-6G: Interactive 3D Wireless Propagation and ISAC Research Platform

目标是形成可复现、可运行、可验证的科研工作站，服务无线通信学习、智能交通研究实验与工程硕博面试展示。用户负责需求、理论学习、实验分析与验收。开发工作以可执行软件、明确模型假设和可追溯结果为依据。

[`plan.md`](plan.md) 是唯一权威路线图，定义阶段顺序和验收标准。本文件记录实施细节和技术调研，实际进展与验证证据见 [`PROGRESS.md`](PROGRESS.md)。

## v0.1 实施与验收

1. 使用 React、TypeScript、Vite、Three.js 和原生 CSS。React 保存节点状态，Three.js 管理 WebGL 生命周期和 OrbitControls。单场景可以用原生 Three.js 直接实现，省下 React Three Fiber 的适配层。浏览器应用无需 Python 进程、后端或模型资产。
2. 场景与 UI 共享右手坐标 `(x, y, z)`，以米为单位。X 为东西向，Y 为南北向，Z 为高度，原点为十字路口中心。项目坐标到 Three.js 的映射为 `(x, z, -y)`。有界位置配置用于保证节点可检查，允许节点和建筑重叠，场景编辑不做碰撞判定。加入射线追踪时单独验证官方场景的轴、原点与尺寸，从已知控制点做往返测试。
3. 桌面工作站以三维画布为中心，左侧编辑场景对象，右侧检查选中节点及场景属性。底部说明传播结果的可用状态。透视/俯视、网格和重置直接作用于画布。场景的程序化几何由版本控制固定。
4. 左侧保留频率（GHz）和发射功率（dBm）输入，采用路线图基线的 3 GHz、30 dBm 作为初始值。v0.1 输入保留于当前页面会话，全场景重置恢复默认。
5. 验收测试运行生产构建并打开本地页面。检查 WebGL 画面、Tx/Rx 默认值、合法/非法位置输入、投影标记变化、旋转、缩放、平移、视角预设、网格、射频输入、全场景重置、WebGL 不可用提示、窄屏布局与页面错误。

## v0.2 实施与验收

- React 提交已应用的 TX/RX 坐标及射频参数。`POST /api/propagation` 接收米制坐标、Hz 与 dBm，返回 `link`（m、dB、ns、dBm）和 `coverage`（平面高度、半边长、单元间距及 dBm 矩阵）。本地 Vite 将同源 API 请求转发给监听在 `127.0.0.1:8000` 的 FastAPI。浏览器仅对结果做单位显示和颜色映射。接口定义与本地代理沿用框架的标准能力。 [FastAPI 请求体](https://fastapi.tiangolo.com/tutorial/body/) · [Vite 代理](https://vite.dev/config/server-options.html#server-proxy)
- 模型使用两端各 0 dBi 的各向同性天线，忽略额外系统损耗，时延为单程 `d/c`。两点距离小于 1 m 时返回 422。覆盖面采样距离小于 1 m 的单元返回 `null`。该阈值用于排除奇点附近的结果，实际远场条件取决于频率和天线尺寸。解析结果与实际城区覆盖的差异还会受遮挡、反射及其他传播机制影响。
- 覆盖面高度取 RX 的 Z 值。矩阵从西到东排列列、从北到南排列行，首格中心为 `(-70.5 m, +70.5 m)`，步长 3 m，共 48 × 48 格。色标固定在 −90 至 −30 dBm，超出范围用端点颜色表示。光栅采样产生空间离散误差，颜色端点饱和也会隐藏范围外的强度差异。模型确定性计算，无随机种子。
- 基线请求如下，TX 与 RX 的三维距离正好为 100 m。解析测试对各显示值使用相应单位的 0.005 绝对容差，并用 Friis 功率比独立核对接收功率。结果须与 UI 的两位小数读数一致。

```json
{
  "tx": { "x": 0, "y": 0, "z": 0 },
  "rx": { "x": 48, "y": 64, "z": 60 },
  "frequency_hz": 3000000000,
  "tx_power_dbm": 30
}
```

## v0.3 实施与验收

- `frontend/src/urbanGeometry.json` 同时定义 Three.js 和 Sionna RT 的 21 栋建筑主体。物理坐标以米为单位，X 东、Y 北、Z 向上，在 Three.js 映射为 `(x, z, -y)`。地面反射面为 Z = 0 m，窗户、标线、路缘和屋顶附属物保留为视觉细节。建筑和地面统一采用 Sionna RT 内置的 ITU-R P.2040-4 混凝土，厚度设为 0.25 m，在 1–100 GHz 内使用 `εᵣ = 5.24`、`σ = 0.0462 × (f/GHz)^0.7822 S/m`。厚度为项目假设，材料参数来自标准的频率拟合。 [Sionna RT 材料文档](https://nvlabs.github.io/sionna/rt/api/radio_materials.html)
- `POST /api/ray-tracing` 以单发单收、V 极化计算直射和一次镜面反射。TX 可选各向同性或垂直偶极子，RX 用各向同性。PathSolver 使用确定性模式、32,768 次采样和种子 42。输出路径首末点为 TX/RX，反射点来自求解器。R、I 为复数基带 CIR 系数的实部和虚部，绝对时延为 τ。路径功率增益为 10 log₁₀(R² + I²) dB。界面中的链路功率以 Pₜₓ 乘线性路径功率增益之和得到，忽略相位干涉。功率时延谱按时延记录各径功率，复数 CIR 保留相位和振幅。 [路径求解器](https://nvlabs.github.io/sionna/rt/api/paths_solvers.html) · [CIR 接口](https://nvlabs.github.io/sionna/rt/api/paths.html)
- RadioMapSolver 以 1,000,000 次采样和种子 42 估计 3 m 单元内的平均 RSS，以 W 到 dBm 的换算 `10 log10(P_W) + 30` 输出。矩阵以北侧为首行，高度与 RX 一致。小于 1 m 的采样单元与无有效贡献的单元留空。TX 与测量面共面时暂不计算覆盖图。样本有限、几何简化、材料参数、电磁机制和色标范围都会影响结果。 [覆盖求解器](https://nvlabs.github.io/sionna/rt/api/radio_map_solvers.html)
- `python -m backend.verify_rt` 运行空场、官方街道、单反射墙、遮挡墙和程序化城市复算。反射点用镜像法验证，空场时延和功率用独立解析式验证。容差为顶点 5 mm、时延 0.02 ns、增益和地图功率 0.02 dB、复数系数实部和虚部 1e−7。结果和实际依赖版本存于 [验证记录](docs/rt-v0.3-verification.json)。

## v0.4 实施与验收

- 固定东向车道由 `frontend/src/trafficRoute.json` 定义，与 Three.js 和 Sionna RT 共用相同米制坐标。接收机由 `(-66, 3, 2)` m 移到 `(66, 3, 2)` m，每 6 m 采样，含两个端点共 23 点。位置时间由 `t = s / v` 换算，`v = 10 m/s`，全程 13.2 s。默认 TX 在 `(-7, 35, 13)` m，3 GHz、30 dBm，两端各向同性且 V 极化。
- `POST /api/traffic/trace` 一次执行同一几何中的逐点求解。每一点沿用 V0.3 的直射和一次镜面反射，种子 42，32,768 次路径采样。最早路径时延为首达时延。多径功率先在线性域求和，再转换为 dBm。缺失路径以空值保存，在曲线上留空。三维回放、读数、曲线和样本表直接使用同一份 API 结果。
- 遮挡对照固定 TX 和射频配置。X = 18 m 时直射首达为 140.335 ns，非相干功率为 −44.174 dBm。X = 24 m 时 TX–RX 直线穿过东侧建筑主体，直射消失，反射首达为 237.065 ns，功率为 −56.390 dBm。无障碍时到达后一坐标的理论直达时延为 153.076 ns，因此路径绕行解释了首达时延增加。
- `python -m backend.verify_traffic` 检查 23 个坐标与时刻、路径长度除以光速、线性功率和、遮挡几何及重算一致性。容差为顶点 5 mm、时延 0.02 ns 和功率 0.02 dB。回放为准静态位置快照，材料和几何简化、有限传播机制和 6 m 采样分辨率会影响结果。连续时变相位和车辆多普勒留待独立验证。 [实际结果](docs/traffic-v0.4-verification.json)

## 技术调研（2026-12-02）

### Web 工作站

Vite 8 要求 Node.js 20.19+ 或 22.12+（不同主版本以项目 `engines` 为准）。Vite 转译 TypeScript，生产构建另跑 `tsc --noEmit`。Three.js WebGLRenderer 需要 WebGL 2，OrbitControls 提供旋转、缩放和平移。Playwright 用 Chromium 驱动测试。 [Vite 安装要求](https://vite.dev/guide/) · [Vite TypeScript 文档](https://vite.dev/guide/features#typescript) · [Three.js 安装指南](https://threejs.org/manual/pages/installation.html) · [Three.js WebGLRenderer](https://threejs.org/docs/#WebGLRenderer) · [OrbitControls](https://threejs.org/docs/#OrbitControls) · [Playwright 浏览器](https://playwright.dev/docs/browsers)

### Sionna RT 与 Windows

- PyPI 在 2026-12-01 发布稳定版 **Sionna RT 2.2.1**。其分发元数据声明 Python ≥3.10，锁定 Mitsuba **3.9.1** 与 Dr.Jit **1.5.0**。官方 2.2 系列教程适用于规划接口。 [PyPI 发布记录](https://pypi.org/project/sionna-rt/2.2.1/) · [2.2.1 分发元数据](https://pypi.org/pypi/sionna-rt/2.2.1/json) · [官方教程](https://nvlabs.github.io/sionna/rt/tutorials)
- Mitsuba 3.9.1 与 Dr.Jit 1.5.0 都发布了 CPython 3.11 Windows x64 wheel。Dr.Jit CUDA 后端要求计算能力至少 7.5、NVIDIA 驱动至少 R535。实机 `nvidia-smi` 报告 RTX 4060 Laptop GPU、计算能力 8.9、驱动 610.88，满足该硬件门槛。CPU 后端需要 LLVM。安装可行性仍需对应版本的 Windows 原生运行验证，尤其应分别检查 CUDA 后端和 `PathSolver` 求解。 [Sionna 安装档](https://nvlabs.github.io/sionna/installation.html) · [Mitsuba wheel](https://pypi.org/project/mitsuba/3.9.1/#files) · [Dr.Jit wheel](https://pypi.org/project/drjit/1.5.0/#files) · [Dr.Jit 变更记录](https://drjit.readthedocs.io/en/latest/changelog.html) · [Windows LLVM 上游问题](https://github.com/NVlabs/sionna/issues/1174)
- v0.3 首先在项目隔离环境固定候选版本并检查包元数据，验证官方空场景的直射，再验证官方街道的 `load_scene`、`PathSolver`、`RadioMapSolver` 和 `Paths.cir()`。记录输入、计算后端、结果与容差。遇到难以解决的本地问题时，可在获准条件下用 Colab 计算并记录导出来源。 [官方教程](https://nvlabs.github.io/sionna/rt/tutorials) · [官方入门示例](https://nvlabs.github.io/sionna/rt/tutorials/Introduction.html) · [官方 API](https://nvlabs.github.io/sionna/rt/api/index.html)

### 与现有项目的关系

| 上游 | 已有能力与许可 | 本项目的研究重点 |
| --- | --- | --- |
| [NVlabs/sionna-rt](https://github.com/NVlabs/sionna-rt) | Apache-2.0。可微无线射线追踪、路径、无线电地图，2.2 系列上游亦包含 RCS | 计划作为 v0.3 数值引擎。重点是可检查的几何和参数约定、模型间对照、可复现研究案例 |
| [NVlabs/sionna-rt-gui](https://github.com/NVlabs/sionna-rt-gui) | Apache-2.0。基于 Polyscope / Dear ImGui 的交互桌面应用，已有路径、无线电地图及结果可视化 | 独立实现浏览器工作站，计划支持可复现的车辆轨迹和部署对照，并保留与 6G-ISAC-Lab 验证成果的接口 |

v0.1 的贡献是原创程序化几何、米制节点编辑、交互视角和可验证的前端工作站。上游代码、地图和三维资产未纳入 v0.1。后续根据实际需要选择图表库及后端接口。
