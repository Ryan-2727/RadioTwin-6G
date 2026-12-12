# 开发进度

## v7.0 性能复核 · 2026-12-12

状态为 `ready_for_review`。只优化 OS-CFAR 的训练样本布局。周期扩展后的输入窗口写入连续的训练向量，并在同一缓冲区中选取第 30 个顺序统计量。保留 7×7 窗口、3×3 保护区、周期边界、Pfa 标定及 API 输出。

- Windows、i7-13650HX、Python 3.11.8、NumPy 2.4.6。对每种尺寸用相同的 18 张种子 173 指数噪声栅格交替计时。256×128 的门限计算中位数为 17.36 → 10.59 ms，256×256 为 37.09 → 22.81 ms。在独立的 `tracemalloc` 测量中，256×256 的峰值分配为 40.50 → 21.03 MiB。统计范围为 OS-CFAR 门限函数，原始数据及对照脚本在 `artifacts/v7-os-cfar/`。
- `python -m ruff check --select E4,E7,E9,F backend` 与 `python -m unittest discover -s backend/tests -v` 通过，单测 24/24。9 个尺寸上的单目标与 Joint OFDM 共 18 个响应逐项相同，`elapsed_ms` 单独排除。新增测试用直接排序核对全部周期边界和并列功率。
- `python -m backend.verify_isac`、`backend.verify_joint`、`backend.verify_road_sensing`、`backend.verify_road_joint` 输出与四份归档逐字节相同。`python -m backend.verify_isac_v7` 和 `.venv-rt` 的 `python -m backend.verify_isac_v7 --rt` 均通过。
- `npm.cmd run build` 和 Chrome CPU 环境 `npm.cmd test` 通过，11 项通过、3 个 CUDA 浏览器用例按设计跳过。本轮进度限于软件 v7.0，科研 V3.0 仍待 V2.0 独立复核及第二个真实使用需求。

## v7.0 Phase 3 · 2026-12-03

状态为 `ready_for_review`。前端和 API 版本 7.0.0。工作台显示 CPU/CUDA RT 能力，支持扫描取消和重跑，复用 WebGL 视口与相机姿态。道路 23 点回放展示雷达、车辆、静态杂波和 LoS 状态，沿线摘要标出遮挡及零多普勒盲区。频谱支持指针和键盘单元读数、三档色标以及带坐标和图例的 PNG。增强处理与 RT 耦合可从界面选择。

- 在 `frontend` 执行 `npm.cmd run build`，TypeScript 与生产构建通过。Chrome 158 的 `npm.cmd test` 在 CPU 环境 11 项通过、3 项 CUDA 用例跳过，在 `RADIO_TEST_RT=1` 的 CUDA 环境 14/14 通过。覆盖扫描中止后重跑、390 px 页面、跨模式画布复用、路段盲区、可交互谱图、PNG 和两类断网归档。新增窄屏用例未记录页面或控制台错误。
- 最终 CPU `unittest` 23/23、Ruff、两套环境 `pip check` 通过。复跑三份历史 ISAC 报告、West Oakland 联合实验和道路移动研究，与原归档逐字节一致。原 CUDA 静态、交通、扫频和 v7.0 真实 CIR 验证全部通过。迁移后的几何输入哈希及三个 RT 科研参考场景与归档一致。
- 修正无噪声 OS-CFAR 零门限的序列化边界，未定义的 dB 裕量返回 `null`，并补充独立单测。浏览器取消测试等待被拦截请求清理完毕后再验证重跑。执行命令、耗时、文件清单及证据链接见 [v7.0 本地交付报告](docs/v7.0-verification.md)。
- GitHub 提交前按批准范围拆分科研复核与 v7.0。自独立检出的科研提交复算联合实验与移动传播，两份 JSON 与归档逐字节一致，14 项单测、生产构建和两项离线回读通过。v7.0 复跑 23 项单测、CPU/CUDA 数值验证与两轮浏览器测试，通过计数同上。现场测量和 LLVM RT 待复核，托管 CI 以推送后的实跑记录为准。

## v7.0 Phase 2 · 2026-12-03

状态为 `ready_for_review`。新增双轴窗、抛物线峰值估计、CA/OS/GO/SO、BPSK/QPSK/16-QAM、ZF/MF、道路复域 MTI 和两条 RT–ISAC 耦合分支。默认请求保持旧字段和算法。通信耦合用单程 CIR、全带宽 LS 导频与等化，静态杂波用同址雷达双程径与可复现的相对功率归一化。三种来源与适用条件见 [v7.0 方法及结果](docs/isac-v7.0.md)。

- `python -m unittest discover -s backend/tests -v` 22/22 通过，Ruff 通过。`python -m backend.verify_isac_v7 --output artifacts/v7-phase2/cpu.json` 通过。四种 CFAR 在 327,680 个单位指数噪声单元上的虚警率为 0.000934–0.001041。近零径向速度的 MTI 命中 0/32，−5.942 m/s 为 32/32。
- `python -m backend.verify_isac_v7 --rt --output artifacts/v7-phase2/cuda.json` 通过。三阶、绕射、多段路径长度、相干功率、时延扩展、带噪与无噪 LS 和单站杂波均用真实 CUDA 数据复核。RT 耦合无噪 16-QAM 为 0/131,072 误码。实际启动 Uvicorn 并检查单目标、联合、道路、链路四种增强响应均返回 HTTP 200，数据符合各自契约。
- `backend.verify_isac`、`backend.verify_joint`、`backend.verify_road_sensing` 输出与 v2/v4/v6 归档逐字节相同。原 CUDA 静态、交通、扫频复算通过，另跑了 `backend.verify_traffic_motion` 归档检查，未匹配路径为 0。证据在 `artifacts/v7-phase2/`。未做实测外场校准，LLVM 仍不可用。

## v7.0 Phase 1 · 2026-12-03

状态为 `ready_for_review`。场景文件迁至 `shared/scenes`，与 Git 基线内容相同。API 增加能力探测和三份 ISAC 响应 Schema。闭锁保护下的固定城市场景在链路、覆盖、交通与扫频之间复用，科研脚本仍可使用原有的独立场景入口。Windows 双服务入口为 `.\scripts\dev.ps1 -Mode cpu` 或 `-Mode rt`。

- CPU 环境 Python 3.11.8 / NumPy 2.4.6。执行 `python -m unittest discover -s backend/tests -v`，14/14 通过。`python -m backend.verify_isac`、`backend.verify_joint`、`backend.verify_road_sensing` 带 `--output` 通过，三份输出与对应 v2.0/v4.0/v6.0 归档逐字节一致。通过 `python -m ruff check --select E4,E7,E9,F backend`。默认样例经新响应 Schema 序列化后除实际耗时外保持一致。
- CUDA 环境 Sionna RT 2.2.1 / Mitsuba 3.9.1 / RTX 4060 Laptop，`cuda_ad_mono_polarized`。执行 `python -m backend.verify_rt`、`backend.verify_traffic`、`backend.verify_experiments` 全部通过。CPU 重算 West Oakland 联合实验并用 `tools/review_research_result.py` 核验，文件 SHA-256 与归档相同。
- 前端 Node 24.15.0，`npm run build` 通过。Chrome 生产预览 `npm test` 的 CPU 模式 10 项通过、3 项 CUDA 用例跳过，CUDA 模式 13/13 通过。实际启动脚本的两个模式，核验 Vite 代理、共享场景引用及能力响应。终止一个本地服务后脚本清理了配对服务。托管 CI 待远端触发，LLVM 初始化失败，CUDA 验证完成。
- 固定 TX `(-7,35,13)` m、RX `(18,3,2)` m、3 GHz、30 dBm、各向同性天线，交通使用默认 23 点。每场景连续 8 次，首个样本排除在热运行中位数之外。无覆盖链路 50.43 → 22.51 ms，含覆盖链路 52.17 → 30.82 ms，交通轨迹 514.47 → 426.25 ms。计时包含求解和结果整理，使用两个进程先后运行，冷启动受 JIT 与驱动缓存影响。原始计时、基线 API 样例和复算输出在 `artifacts/v7-phase1/`。

## 长期研究路线 · 2026-12-03

按用户提供的长期路线第 11–13 节推进。阶段编号与发布软件 6.0.0 分别记载。V1.1–V2.0 已形成 `ready_for_review` 的本地证据，复核入口、实验哈希和运行方法见 [阶段复核指南](docs/research-review.md)。

- V1.1 用 CUDA 重跑原解析和几何对照，并将覆盖预算从 100 万加到 200 万。共同有效格的 RSS 差值 P95 为 0.821 dB，有效比例变化 0.304 个百分点。五次热运行中位数为 63.53 ms，另保留冷启动和两种显存统计范围。[数值与性能记录](docs/research-v1.1-rt-baseline.md)
- V1.2 导入可追溯的 West Oakland 历史地图，四个控制点的最大投影差值 0.000785 m，CUDA 直射状态与几何判断一致。V1.3 在程序化车道验证单程多普勒和 33 条路径的 1 ms CIR 短窗，最大相位误差 0.001733 rad。[地图](docs/research-v1.2-west-oakland.md) · [移动传播](docs/research-v1.3-motion.md)
- V1.4 在同一轨迹保留同频双站的阴性结果，达标覆盖从 31/38 降到 19/38。V1.5 验证 2×2 复数信道、25° 控制波束及编组方式，V1.6 验证双目标分离与四分之一距离栅格的合峰。[部署](docs/research-v1.4-deployment.md) · [阵列](docs/research-v1.5-arrays.md) · [感知](docs/research-v1.6-sensing.md)
- V2.0 在同一 West Oakland 轨迹时刻比较两处单站部署，覆盖为 31/38 与 38/38，目标检出为 50/76 与 72/76。从地图重新运行 CUDA 后生成的联合结果、干净 Windows CPU 环境复算的结果及归档 SHA-256 一致。标准库复核脚本从 CIR 和候选重算主要结果。生产构建、14 项 Python 单测、CPU 浏览器 10 项和 CUDA 浏览器 13 项通过。断网回读包括旧扫描和新轨迹，能够拒绝错误单位、计数和版本。[联合实验](docs/research-v2.0-road-joint.md)
- 项目负责人选择先交付复核包，再安排复核资源。V3.0 及后续阶段保留待完成。独立复核者、后续道路留出、外部课题和维护接手证据尚待落实。当前证据适用于所列仿真场景。

## v6.0 · 2026-12-03

状态为 `ready_for_review`。前端与 API 版本均为 6.0.0。ISAC 的 **Road sensing** 支持沿 23 点选取快照、切换三种同噪声条件和导出带几何来源的 JSON。[运行截图](docs/workstation-v6.0-road.png)

- 同一场景分别计算无杂波、有静态杂波、零多普勒抑制。X = 18 m 处，32 个种子下车辆真值栅格命中数依次为 31、0、31。X = −6 m 处，抑制将零多普勒车辆真值栅格一并去掉，命中数由 32 降至 0。三条件按同一峰值归一化，抑制后 CFAR 门限按有效训练单元数重算。复算 JSON 与归档逐字节一致。[方法与实验记录](docs/road-sensing-v6.0.md)
- Windows 项目环境的 Python 单测 14/14 通过。生产构建通过，CPU 浏览器测试 9 项通过、3 项 CUDA 用例按设计跳过，CUDA 全量浏览器测试 12/12 通过。静态 RT、车辆轨迹、参数扫描三项验证复跑通过。实际启动 Uvicorn、Vite Dev 与 Vite Preview，核对 API、条件切换、JSON 导出、错误输入和 390 px 布局。
- 范围为准静态直接回波与程序化静态散射点。现场校准、连续轨迹相位和项目负责人验收待完成。远端运行见 [CPU checks](https://github.com/Ryan-2727/RadioTwin-6G/actions/workflows/cpu-checks.yml)。
- 项目负责人确认暂无实测记录。已整理 [实地采样与验收方案](docs/field-calibration-v6.0.md)，包含测量真值、拟合与留出、误差指标及数据交接格式。
- V4.0 远端日志显示原工作流在 Ubuntu 软件源更新阶段达到作业时限。V6.0 CI 使用 GitHub 托管 runner 预装 Chrome，并保留 Playwright 工作站回归。
- V6.0 发布提交 `319ebdf` 的 [GitHub Actions #5](https://github.com/Ryan-2727/RadioTwin-6G/actions/runs/47010109971) 已通过数值检查、生产构建、Chrome 工作台回归和离线回读。
- 2026-12-03 按路线图复验发布提交。Python 3.11.8 / NumPy 2.4.6 环境中 14 项单测及 V2.0、V4.0、V6.0 数值验证通过，V6.0 复算 JSON 与归档 SHA-256 一致。生产构建通过。Chrome 158 生产预览的 CPU 回归为 9 项通过、3 项 CUDA 用例跳过。RTX 4060 Laptop GPU 的静态 RT、23 点轨迹、两组参数扫描和 CUDA 浏览器 12/12 均通过。Vite Dev 与 Uvicorn 在备用端口联调，核对 API 版本、界面单位、抑制切换、导出与响应一致及 390 px 布局。
- `plan.md` 当前最后一个里程碑为 V6.0，所列工程验收项已复验，状态保留为 `ready_for_review`，等待项目负责人验收。实地校准待现场采样。

## v5.0 · 2026-12-03

状态为 `ready_for_review`，由 V6.0 工作台交付。共享原有道路与建筑坐标，计算径向速度、往返时延、直接可见性和相对 R⁻⁴ 衰减。23 点可见性均与归档的 CUDA Sionna RT 直射状态一致。与独立中心差分的最大速度差为 1.26 × 10⁻⁹ m/s。X = 18 m 时距离 42.071 m、径向速度 −5.942 m/s，X = 24 m 时直射被第 9 栋建筑遮挡。

## v4.0 · 2026-12-03

状态为 `ready_for_review`。前端和 API 版本均为 4.0.0。将通信 BER 安排在 V3.0 多目标感知之后，通过同一 BPSK 数据栅格驱动两个接收分支。ISAC 中的 **Joint OFDM** 支持 0–4 个目标、独立噪声设置、CA-CFAR 候选、通信误码统计和联合 JSON 导出。默认工作台在 4 dB 下得到 391/32,768 个误码，同时报告两个目标候选。[运行截图](docs/workstation-v4.0-joint.png)

- 无噪声 524,288 比特零误码。0、2、4、6 dB 各解码 524,288 比特，理论 BER 均落在对应 99.9% Wilson 区间。V2.0 数值复算与原归档逐字节一致，V4.0 同环境复算也与归档逐字节一致。[模型与统计记录](docs/ofdm-v4.0.md)
- Windows 项目环境 `pip check`、Python 单测 11/11、生产构建通过。CPU 浏览器 8 项通过、3 项 CUDA 用例按设计跳过，CUDA 全量浏览器回归 11/11 通过。静态 RT、车辆轨迹、参数扫描三组 CUDA 数值验证均通过，LLVM 初始化仍不可用。实际启动 Uvicorn、Vite Dev 和 Vite Preview，核对示例请求、UI、导出、格式拒绝和 390 px 表格显示。
- 仿真采用单位增益 AWGN 通信链路及独立单站点目标回波。现场校准、道路几何耦合和非均匀杂波待验证。GitHub Actions 配置包含新增数值实验，远端 CI 和项目负责人验收待完成。
- GitHub 发布前核对默认分支为 `main`，本地与远端基线一致。复跑 Python 11 项测试、V2.0 与 V4.0 数值实验、生产构建和 CUDA 浏览器 11 项回归，均通过。
- 提交 `3c4e23d` 已推送到 GitHub `main`。该次 GitHub Actions 的数值验证与生产构建通过，Chromium 安装步骤取消，远端浏览器回归跳过。

## v3.0 · 2026-12-03

状态为 `ready_for_review`，由 V4.0 工作台交付。以 7 × 7 CA-CFAR 窗口的 40 个训练单元估计线性功率门限，对原始 FFT 栅格的局部峰值报告候选。400 帧纯噪声下，1% 和 0.1% 名义虚警率对应实测 1.0105% 和 0.09383%。两目标实验中，弱目标在参考回波 SNR 从 −20 dB 增至 −8 dB 时由 29/128 次命中增至 128/128。手算门限、周期边界和栅格内双目标验证通过。[数值记录](docs/ofdm-v4.0-verification.json)

## v2.0 · 2026-12-03

状态为 `ready_for_review`。项目负责人确认在本仓库独立验证最小 OFDM 基线，并接入 V2.0 以补齐 V0.6。前端与 API 版本均为 2.0.0。

- [ISAC 工作区](docs/workstation-v2.0-isac.png) 通过 `POST /api/isac/ofdm` 计算单站单目标距离–多普勒谱，显示真值、估计、带符号误差和 FFT 栅格，支持带配置与来源信息的 JSON 导出。默认 80 m、−12 m/s 的目标估计为 78.070953 m、−11.710643 m/s。
- 独立算法的四项测试通过。对 48 个固定种子目标执行四组配置，共 192 次估计，距离与速度误差均在半个相应 FFT 栅格加浮点容差内。子载波数倍增使距离栅格从 19.518 m 缩小到 9.759 m，符号数倍增使速度栅格从 4.684 m/s 缩小到 2.342 m/s。干净 CPU 环境复算的 JSON 与归档逐字节相同。[模型、命令和实验说明](docs/isac-v2.0.md)
- Windows 干净目录从缓存复装锁定的 Python 与前端依赖。`pip check`、Python 单测 8/8、生产构建和 Chrome CPU 浏览器回归 7 项通过，3 项 CUDA 用例按设计跳过。RTX 4060 的 CUDA 浏览器全量回归 10/10 通过。静态 RT、车辆轨迹、参数扫描三个 CUDA 数值验证均通过。LLVM 初始化仍不可用。
- 实际启动 Uvicorn、Vite Dev 和 Vite Preview，核对界面、API 与导出数值，检查输入拒绝、失败重试、过期结果隐藏和 390 px 布局。CI 已加入 OFDM 数值验证，GitHub Actions 和项目负责人验收待完成。
- 模型适用于理想单站单目标仿真。使用独立的双程回波来估计感知峰值。测量校准、CFAR、通信 BER 和与道路几何耦合的感知留待后续验证。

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
