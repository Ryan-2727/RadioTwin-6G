# 开发进度

## v1.0.0 · 2026-12-02

无线传播工作台状态为 `ready_for_review`。项目负责人批准 1.0 按无线传播范围交付，项目代码采用 [MIT](LICENSE)。独立 ISAC 集成等待算法验收。发布材料面向现有 GitHub 仓库的 `main`。

- [README](README.md) 更新版本、三种启动路径、架构和模型局限，加入 [变更记录](CHANGELOG.md)、[第三方归属](THIRD_PARTY_NOTICES.md)、[100 m 解析输入](examples/free-space-100m.json) 和 [可重跑的扫频配置](examples/frequency-sweep-config.json)。
- [75.52 秒实录](docs/radiotwin-v1.0-demo.mp4) 由 Chrome 实际操作录制，包含自由空间、车辆遮挡、CUDA 扫频和离线回读，使用 H.264 编码。已完整解码并抽查画面、单位和字幕。另附 [运行截图](docs/workstation-v1.0.png)、[三分钟演示顺序](docs/demo.md) 和 [核心结果一页说明](docs/core-results.md)。
- Windows 临时干净目录执行 `npm ci`、`npm run build` 并复装 CPU 和 CUDA 要求，两套环境 `pip check` 通过。Python 解析测试 4/4，CPU 浏览器 6 项通过、按设计跳过 3 项 CUDA 用例。使用新 CUDA 环境运行 `backend.verify_rt`、`backend.verify_traffic` 和 `backend.verify_experiments`，随后启用 CUDA 的浏览器全量回归 9/9 通过。
- 实际启动 Uvicorn、Vite dev 和 Vite Preview。100 m 示例返回 81.990208 dB、333.564095 ns 和 −51.990208 dBm。界面读取样例扫频配置后完成重算并导出，功率和首达时延与归档记录在 0.02 dB、0.02 ns 内一致。Chrome 在断网情况下通过纯前端回读两个真实 CUDA 记录，全程零 API 请求。本机 Chrome 使用 RTX 4060 渲染，射线追踪使用 `cuda_ad_mono_polarized`。LLVM 初始化仍不可用，CPU 入口使用自由空间解析模型。

## v0.8.0 · 2026-12-02

传播工作台状态为 `ready_for_review`，等待项目负责人验收。

- 增加 [CPU 回归工作流](.github/workflows/cpu-checks.yml)。GitHub Actions 使用 Ubuntu、Python 3.11、Node.js 24 和 Playwright Chromium，覆盖自由空间模型、生产构建、浏览器交互和离线复核。Windows 本地将锁定的 CPU 依赖装入新虚拟环境，`pip check` 和 4 项 Python 测试通过。在独立目录执行 `npm ci`、`npm run build`，CPU 浏览器测试 6 项通过，3 项 CUDA 用例按设计跳过。
- RTX 4060 Laptop GPU 的静态射线追踪、23 点交通轨迹和两个参数扫描均通过数值复算。启用 CUDA 后 Chrome 浏览器回归 9/9 通过。用 Vite 开发入口和 Uvicorn 实际验证解析计算、实时扫频、离线回读和前后端版本，Chrome 使用本机 RTX 4060 的 WebGL 渲染。见 [运行截图](docs/workstation-v0.8.png)。
- [README](README.md) 提供纯前端、CPU 和 CUDA 三种本地启动方式、回归命令和三步演示。本阶段验收范围是传播工作台。独立 ISAC 研究仍处于 Phase 0，V1.0 的公开发布仍需对应阶段验收。

## v0.7.0 · 2026-12-02

状态为 `ready_for_review`。

- Offline 页面支持回读 V0.5 的结果 JSON，标注 Precomputed 和原始 `ray_traced` 来源，复用原始结果图表。回读在浏览器中完成。`/?mode=offline` 直接进入复核页面。
- 校验场景和文件版本、扫描值、求解器元数据、路径端点和长度、时延、CIR 功率增益及线性功率之和。容差为 5 mm、0.02 ns 和 0.02 dB。检查提供数值一致性证据，实验来源由文件及其发布渠道提供。
- CPU 浏览器回归使用实际两份 CUDA 记录，在网络断开状态下显示原有数值。测试拒绝错误版本、场景、顺序、功率、时延、坐标、损坏 JSON 和超限文件，未发出 API 请求。另用 Vite 开发入口加载高度记录并核对四行数据。

## v0.6 · 2026-12-02

状态为 `blocked`。独立 `6G-ISAC-Lab` 项目仍在 Phase 0，现有 64 Hz FFT 自检只验证基础工具。按路线图，OFDM 回波模型、距离–多普勒估计和相应的真实性验收留待独立科研验证。V0.7 和 V0.8 继续推进已验证的传播工作台。

## v0.5.0 · 2026-12-02

状态为 `ready_for_review`。

- 工作台支持固定链路的载频或 TX 高度扫描 (2–12 点)。每点使用 Sionna RT 求解，界面显示实际完成点数和失败点。设置变化后隐藏旧结果。可保存并载入配置，导出带路径、输入、实验 ID、耗时和求解器元数据的 JSON，以及用于独立分析的 CSV。
- 两组 CUDA 实验共 8 个求解点。固定坐标时，3–6 GHz 的非相干路径功率下降 6.021 dB，首达保持 133.467 ns。固定 3 GHz 时，TX 由 12 m 升至 24 m，首达由 126.798 ns 升至 142.655 ns。实验配置、模型假设、真实数据、独立公式验证和复算命令见 [实验说明](docs/experiments/README.md)。
- 运行 `npm run build`、Python 自由空间测试和启用真实 RT 的 Chrome 集成用例。独立 V0.5 浏览器用例通过，覆盖两个扫描轴、表格与下载数据、配置重新执行、无效配置和求解异常。复核桌面和 390 px 窄屏画面。

## v0.4.0 · 2026-12-02

当前里程碑状态为 `ready_for_review`，等待项目负责人验收。

### 已实现

- 在同一程序化十字路口加入固定东向车道和移动接收机。路线从 `(-66, 3, 2)` m 到 `(66, 3, 2)` m，以 6 m 间距采集 23 点。默认速度 10 m/s，完整回放对应 13.2 s。
- `POST /api/traffic/trace` 通过 Sionna RT 按位置求解，返回配置、采样坐标和时刻、直射状态、实际路径、非相干功率与首达时延。工作台提供播放、暂停、逐点定位、两张时间曲线和完整样本表。
- Traffic 模式可调整 TX 和射频参数。下一次求解生成相应的轨迹结果。旧数据会随参数变化隐藏，回放与静态模式共用场景，但各自保留节点位置。

### 验证记录

| 检查 | 结果 |
| --- | --- |
| 场景及传播复算 | `python -m backend.verify_traffic` 通过。23 点内 7 点有直射、7 点仅有反射、9 点无建模路径。逐点验证坐标、时刻、路径长除以光速、线性功率和与复算一致性。路径顶点容差 5 mm，时延 0.02 ns，功率 0.02 dB |
| 遮挡对照 | 同一 TX `(-7, 35, 13)` m、3 GHz、30 dBm 下，X = 18 m 时首达 140.335 ns、功率 −44.174 dBm，X = 24 m 时东侧建筑遮挡直射，首达变为反射，237.065 ns、−56.390 dBm。分别变化 +96.73 ns 和 −12.22 dB |
| 工作台 | `npm run build` 通过。启用真实 RT 的 Chrome 集成测试 7/7 通过，覆盖播放、暂停、回到起点、滑块与键盘定位、节点位置、样本表、功率更新和既有静态模式。开发入口实际使用 RTX 4060 渲染，复核桌面和 390 px 窄屏 |
| 运行环境与回归 | Windows 11，Python 3.11.8，Sionna RT 2.2.1，Mitsuba 3.9.1，Dr.Jit 1.5.0，RTX 4060 Laptop GPU 使用 `cuda_ad_mono_polarized`。`pip check`、静态 RT 验证和 Python 自由空间测试 4/4 通过 |

逐点真实求解数据和实验配置见 [数值记录](docs/traffic-v0.4-verification.json)，同一遮挡点的可视化见 [运行截图](docs/workstation-v0.4.png)。

### 边界与下一阶段

车速只用于位置到时间的换算，传播结果属于准静态快照。缺失路径留空，连续时变相位与多普勒尚未验证。下一阶段按路线图加入配置、参数扫描和可复现的对照实验。

## v0.3.0 · 2026-12-02

当前里程碑状态为 `ready_for_review`，等待项目负责人验收。

### 已实现

- 在项目内的 `.venv-rt` 接入 Sionna RT，使用与 Three.js 共用的 21 栋建筑主体和理想化混凝土地面，计算直射和一次镜面反射。
- 工作台可切换自由空间与射线追踪。射线追踪支持各向同性或垂直偶极子 TX，生成三维路径、每径绝对时延与复数 CIR、链路非相干功率以及 48 × 48 的 RX 高度处 RSS 网格。更新参数后重新运行，过期路径和结果会隐藏。
- `POST /api/ray-tracing` 与界面 JSON 下载提供位置、路径顶点、CIR、覆盖网格和求解元数据。材料、采样、单位、坐标与误差说明见 [实施计划](PROJECT_PLAN.md#v03-实施与验收)。

### 验证记录

| 检查 | 结果 |
| --- | --- |
| 隔离环境与后端 | Windows 11、Python 3.11.8、Sionna RT 2.2.1、Mitsuba 3.9.1、Dr.Jit 1.5.0、NumPy 2.4.6、SciPy 1.17.1，`pip check` 通过。RTX 4060 Laptop GPU、驱动 610.88 实际运行 `cuda_ad_mono_polarized`。LLVM 后端初始化失败，未将 CPU 后端列为已验证能力 |
| 空场与官方示例 | 3 GHz、30 dBm、100 m、两端各向同性 V 极化，实算 333.564 ns 和 −51.990 dBm，均在各自 0.02 的绝对容差内。官方 `simple_street_canyon` 返回 1 条直射及 3 条反射，Z = 2 m 的网格有 539 个单元得到有效值 |
| 独立几何对照 | 单薄墙场景有 1 条直射和 1 条反射，反射点距镜像法预期位置小于 5 mm，时延 93.174 ns。将墙置于两节点之间后，当前传播机制下无有效路径 |
| 程序化城市复算 | 默认场景得到 1 条直射、2 条反射和 1,076 个有数值的覆盖单元。固定配置重复运行的路径顶点、时延、增益、复数系数和网格在约定的容差内一致。TX 功率增加 10 dB 时有效覆盖值增加 10 dB |
| 运行与回归 | Python 自由空间测试 4/4、`python -m backend.verify_rt`、`npm run build` 和启用真实 RT 的 Chrome 集成测试 6/6 均通过。核对 API、渲染路径、逐径表格、覆盖有效单元和下载 JSON。开发入口使用 RTX 4060 实际渲染并比对桌面与 Chrome 窄屏截图 |

复现实验的实际路径、系数、覆盖矩阵和容差见 [数值记录](docs/rt-v0.3-verification.json)，浏览器结果见 [运行截图](docs/workstation-v0.3.png)。

### 边界与下一阶段

当前几何及材料未经实测校准。覆盖图是有限采样下理想各向同性接收机的单元平均 RSS。链路汇总忽略相位干涉。两个节点等高时保留链路结果，覆盖图留空。下一阶段按计划在可复现道路场景上加入车辆轨迹和位置采样。

## v0.2.0 · 2026-12-02

当前里程碑状态为 `ready_for_review`，等待项目负责人验收。

### 已实现

- Python 自由空间模型与 FastAPI `POST /api/propagation`。计算三维距离、FSPL、单程时延和接收功率，并在 RX 高度上计算 48 × 48 个覆盖单元。
- 工作台自动重新计算已应用的坐标、载频和发射功率。结果区显示计算中、完成、无效输入和 API 失败后的重试操作。覆盖图固定 −90 至 −30 dBm 色标，标注平面高度、3 m 间距、方向和模型假设。
- 模型使用 0 dBi 天线增益，只考虑自由空间传播。两节点间距小于 1 m 时拒绝计算，覆盖面中距 TX 小于 1 m 的采样返回空白。公式、尺度、坐标及接口基线见 [实施计划](PROJECT_PLAN.md#v02-实施与验收)。

### 验证记录

| 检查 | 结果 |
| --- | --- |
| Python 模型 | `python -m unittest discover -s backend/tests -v`，4/4 通过。覆盖三维基线、距离与频率倍增、发射功率偏移、非法输入和覆盖面采样 |
| 数值与 API | TX (0, 0, 0) m、RX (48, 64, 60) m、3 GHz、30 dBm 时，API 返回 100 m、81.990208 dB、333.564095 ns、−51.990208 dBm。基线各读数绝对容差为相应单位的 0.005。固定频率时距离翻倍增加 6.020600 dB 路损，发射功率增加 10 dB 时接收功率增加 10 dB |
| 生产构建与集成 | `npm run build` 通过。Chrome 驱动的 `npm test` 5/5 通过，覆盖 WebGL 工作台、390 px 布局、WebGL 不可用时的计算、HTTP 422、UI 与 API 数值一致、重算、重置和 API 失败后重试 |
| 开发入口与截图 | Uvicorn 和 Vite 通过本地入口联调。Chrome 158.0.8127.91 使用 ANGLE、NVIDIA RTX 4060 Laptop GPU、Direct3D 11 渲染，未记录页面异常。复核桌面和窄屏截图，README 使用实际开发入口的 [桌面截图](docs/workstation-v0.2.png) |
| 环境 | Windows，Python 3.11.8，FastAPI 0.165.0，Uvicorn 0.55.0，Node.js 24.15.0，Vite 8.1.5。项目 `.venv` 依赖与 `backend/requirements.txt` 一致，`pip check` 通过 |

### 边界与下一阶段

覆盖图表示自由空间解析接收功率，当前未进行建筑遮挡、反射、射线追踪或实测校准。移动端仅做 Chrome 窄屏模拟，未做实体手机和其他系统的兼容性测试。V0.3 的下一项是隔离验证 Sionna RT 官方最小场景和实际计算后端。

## v0.1.0 · 2026-12-02

从空目录建立本地 Git 项目及浏览器工作站。当前版本可配置和检查三维场景，传播求解器状态为 `Solver inactive`。

验收状态为 `ready_for_review`，等待项目负责人验收。

### 已实现

- 144 × 144 m 的原创程序化城市十字路口，包含道路、标线、地面和 21 栋建筑。
- TX-01 与 RX-01 的位置编辑、范围校验、场景标记选择和实时坐标检查。X、Y 范围为 −72 至 72 m，Z 范围为 0 至 60 m。
- 发射机参数包含频率（初始 3 GHz）和发射功率（初始 30 dBm）。值保留于页面会话，全场景重置恢复初始值。
- WebGL 2 相机旋转、缩放和平移，含透视、俯视、画面重新取景、地面网格及全场景重置。WebGL 不可用时仍可编辑节点位置。
- 固定了前端依赖版本和坐标映射。上游版本、Windows 兼容性调研、差异化设计及后续验收见 [PROJECT_PLAN.md](PROJECT_PLAN.md)。

### 验证记录

| 检查 | 结果 |
| --- | --- |
| Windows 项目环境 | 实机报告 Intel Core i7-13650HX、RTX 4060 Laptop GPU（8188 MiB，驱动 610.88）；Node.js 24.15.0、npm 11.12.1、Python 3.11.8、Git 2.54.0、Chrome 158.0.8127.91 |
| 锁文件依赖复装 | `npm ci --offline --no-audit --no-fund --cache ..\\.npm-cache` 通过，使用首次从 npm 官方仓库下载的项目缓存 |
| 类型检查和生产构建 | `npm run build` 通过，含 `tsc --noEmit` |
| 生产预览回归 | 更新发射参数后使用 Chrome 无头模式和 SwiftShader 连续运行两轮，均为 3/3 通过。覆盖桌面场景、合法与非法坐标输入、双节点位置更新、相机和重置、网格、发射参数、390 px 布局及 WebGL 不可用场景 |
| 开发入口 | Vite 在 `http://127.0.0.1:5173/` 启动，通过实际 Chrome 页面加载检查。ANGLE 报告 NVIDIA RTX 4060 Laptop GPU，Direct3D 11 |
| 截图复核 | 检查了 1440 × 960 桌面和 390 × 844 窄屏画面。README 引用开发入口使用本机 GPU 渲染的 [桌面截图](docs/workstation-v0.1.png) |

### 本阶段边界

- 几何用于配置和检查，包含路面视觉细节。当前允许节点与建筑几何重叠，未做碰撞判定。
- 传播损耗、热力图、实际路径以及 ISAC 算法留待对应版本。Sionna RT 的版本和依赖已查证，尚未安装或运行求解。移动端只做桌面 Chrome 模拟布局检查。

### v0.1 后续计划

v0.2 先实现纯数值自由空间模型，以已知距离和频率核验 FSPL、接收功率和传播时延。通过解析值回归测试后连接现有节点编辑，并在覆盖图中明确标注自由空间假设、接收平面高度和单位。
