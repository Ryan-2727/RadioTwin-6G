# RadioTwin-6G 项目计划

**中文名称**：面向智能交通与通感一体化的交互式三维无线传播仿真平台

**英文名称**：RadioTwin-6G: Interactive 3D Wireless Propagation and ISAC Research Platform

目标是形成可复现、可运行、可验证的科研工作站，服务无线通信学习、智能交通研究实验与工程硕博面试展示。用户负责需求、理论学习、实验分析与验收。开发工作以可执行软件、明确模型假设和可追溯结果为依据。

## 版本路线与验收

| 阶段 | 范围 | 主要验收依据 |
| --- | --- | --- |
| v0.1 三维工作站 | 程序化城市街道、地面、道路、建筑、Tx/Rx、位置编辑、相机与重置、状态面板 | 本地启动。真实 WebGL 画面和各项交互通过浏览器检查 |
| v0.2 自由空间 | 三维距离、FSPL、发射功率、天线增益、接收功率、时延和自由空间覆盖网格 | 已知解析解回归测试。图表与数值带单位，显示自由空间假设 |
| v0.3 射线追踪 | Sionna RT 过程、官方场景、天线与频率、路径增益和时延、覆盖、CIR、结果渲染 | 独立求解并导出真实路径与覆盖数据。至少用官方示例或自由空间理论交叉核验。校验场景与节点坐标 |
| v0.4 智能交通 | 道路车辆、可配置轨迹、沿轨迹准静态采样、功率和多径、部署比较。条件成熟时加入铁路场景 | 用相同轨迹与采样条件复现实验。记录静态快照、准静态和连续时变各自的证据 |
| v0.5 实验工作台 | 保存和加载参数，频率、功率、高度和位置对比，有限批量实验，导出 JSON/CSV/数组及图表 | 用导出的参数、模型版本和种子重跑关键对照，比较结果及误差 |
| v0.6 ISAC | 接口接入 6G-ISAC-Lab 已验证算法。OFDM、感知目标与回波、时延、速度、距离–多普勒、CFAR 和性能分析 | 记录单站/双站、散射和运动模型，与已知目标参数交叉验证，单独论证感知回波 |
| v1.0 正式发布 | 中英文文档、架构图、真实截图与实验、教程、一键启动、自动测试与 CI、许可证及第三方声明、局限、演示流程和版本记录 | 从干净环境安装并跑通代表性演示及实验。可选的预计算演示明确标注数据来源及模式 |

## v0.1 实施与验收

1. 使用 React、TypeScript、Vite、Three.js 和原生 CSS。React 保存节点状态，Three.js 管理 WebGL 生命周期和 OrbitControls。单场景可以用原生 Three.js 直接实现，省下 React Three Fiber 的适配层。浏览器应用无需 Python 进程、后端或模型资产。
2. 场景与 UI 共享右手坐标 `(x, y, z)`，以米为单位。X 为东西向，Y 为南北向，Z 为高度，原点为十字路口中心。项目坐标到 Three.js 的映射为 `(x, z, -y)`。有界位置配置用于保证节点可检查，允许节点和建筑重叠，场景编辑不做碰撞判定。加入射线追踪时单独验证官方场景的轴、原点与尺寸，从已知控制点做往返测试。
3. 桌面工作站以三维画布为中心，左侧编辑场景对象，右侧检查选中节点及场景属性。底部说明传播结果的可用状态。透视/俯视、网格和重置直接作用于画布。场景的程序化几何由版本控制固定。
4. 验收测试运行生产构建并打开本地页面。检查 WebGL 画面、Tx/Rx 默认值、合法/非法位置输入、投影标记变化、旋转、缩放、平移、视角预设、网格、相机和全场景重置、WebGL 不可用提示、窄屏布局与页面错误。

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
