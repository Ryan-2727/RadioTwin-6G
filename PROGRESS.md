# 开发进度

## 公开文档与复现入口整理 · 2026-12-26

- README 以工作台能力、关键仿真结论、快速启动、架构和复现资料为主线，展示 v7.0 OSM 走廊运行截图。更新操作指南、结果概览、道路实验复现说明及 V10.3 版本记录。路线图去除通用工作指令模板，保留研究里程碑和验收标准；维护约定与历史验证记录继续有效。
- 区分仿真数值与现场测量，注明 V10.2 的 MAE 命中子集。根据 V10.3 原始 JSON，将 ICI 与解析公式的相对差上限从 0.11% 核正为 0.12%。本轮为文档整理，未更改计算模型、API、测试代码、配置或实验归档。
- 本地验证：`pip check`、Ruff、后端单测 47/47、Vite 生产构建、CPU 浏览器回归 11/11（3 项 CUDA 专用用例跳过）、CUDA 浏览器回归 14/14、`backend.verify_isac`、`backend.verify_joint`、`backend.verify_road_sensing` 与 `backend.verify_isac_v7` 均通过。两条道路联合结果复算与归档 SHA-256 逐字节一致，分别为 `a5a19dfa...` 和 `c3d23a84...`。
- 2026-12-26 负责人审核通过本轮文档改动并授权同步至 GitHub `main`。未重新开展外场校准、异机验证或跨组织独立验收。

## 实验演示材料与临时环境清理 · 2026-12-20

- 提交 [de0eb13](https://github.com/Ryan-2727/RadioTwin-6G/commit/de0eb13) 触发的远端 **CPU checks** [run 50629182695](https://github.com/Ryan-2727/RadioTwin-6G/actions/runs/50629182695) 已绿灯通过。
- 补充 [研究结果概览](docs/core-results.md) 及 [工作台操作指南](docs/demo.md)，覆盖软件 v7.0、研究 V10.3 以及本地离线回读路径。个人答辩准备材料另行保存在本地归档中。
- 清理 `artifacts/research-v10.0/` 中旧自检目录（`acceptance-run-2026-12-20`、`checklist-cpu-check`、`checklist-maintainer-check`）内可重建的 `.venv`、`.venv-rt`、`node_modules` 及解压源码副本，完整保留所有历史报告、日志、输出、截图及 `acceptance-run-2026-12-20-final/` 全量纯净归档。

## 研究 V10.3 高动态时域 ICI 与两径遮挡集成 · 2026-12-20

- 完成姊妹仓库 `6G-ISAC-Lab` Phase 4/5 收口（新增 4 项 Phase 5 自动化单测 `tests/test_phase5_mobility_multipath.py`，全仓 20/20 通过，按阶段提交 `af3095a` / `02272eb` 并推送至 `6G-ISAC-Lab` 的 `origin/main`）。
- 在 `RadioTwin-6G` 新增 `backend/isac_high_mobility.py`、`backend/verify_road_high_mobility.py` 与 `backend/tests/test_isac_high_mobility.py`，将 `6G-ISAC-Lab` Phase 5（`02272eb`）已验证的时域 ICI、逐采样帧内距离走动及两径 LOS/NLOS 遮挡回波接入 24 GHz 共享帧与冻结 OSM 走廊对照，保持既有 V2.0–V10.2 默认接口与归档哈希零变更。[方法与实测记录](docs/research-v10.3-high-mobility-integration.md)
- 仿真结果：24 GHz 速度扫描中，10 m/s 的 ICI 为 `0.058%`，60–120 m/s 时升至 `2.088%–8.145%`（与解析公式相对差小于 0.12%，2026-12-26 根据原始记录核正）；在 Martigny B 站 29 个建筑遮挡点上，两径 NLOS 模型在 10 m/s 与 60 m/s 下均触发 `29/29` 副径误锁（+29.28 m、反号速度）。Ruff、后端单测 **47/47**、`npm audit`（0 漏洞）、Vite 8.4.4 构建与 Chrome CPU 回归 **11/11** 全部通过。

## 研究 V10.0 / V3.0 单团队技术复验 · 2026-12-20

- 推送提交 [fe06e57](https://github.com/Ryan-2727/RadioTwin-6G/commit/fe06e579309348ff83cf1db908268a01ec61c955) 触发的远端 **CPU checks** [run 50625588595](https://github.com/Ryan-2727/RadioTwin-6G/actions/runs/50625588595) 通过。
- 针对修补后的 V10.0 候选包（`B58AD1B9...`，210/210 文件通过）与外层补证转发包（`68F97669...`），在独立临时环境完成全量纯净复验并归档至 `artifacts/research-v10.0/acceptance-run-2026-12-20-final/`（不含 `.venv` 与解压源码）：包含 Bern/Zürich/Martigny CPU 复算与评分、Zürich RTX 4060 CUDA 重算、Bern CSV（含 `total_outage_s`）、V9.0 卢塞恩仓库外路径实算与平台回放、V3.0 双案例 CPU+CUDA 复跑、V9.1 旧/新/回退三次 West Oakland 复算（均为 `A5A19DFA...`）与 CSV 迁移，以及 5 张 Chrome 159 断网回读截图（Bern、Zürich、V3.0 West Oakland、V3.0 程序化路口、V3.0 旧扫频 4 行兼容，0 API 请求、0 报错）。
- 按项目负责人确认“当前无真实外部团队参与”的事实，已在本地 `artifacts/research-v10.0/acceptance-run-2026-12-20-final/` 归档 `V3.0-独立复核与验收表-已填.md` 与 `V10.0-单团队技术验收与正式签收定界表.md`。**单团队工程与数值技术验收通过**，外部团队独立复核、外部维护接手人签字、异机 CUDA、LLVM CPU RT 与外场实测校准待补证。

## 研究 V10.0 送审包与 V10.2 审核修补 · 2026-12-20

- 修补核验与导入工具边界缺陷：`tools/review_research_result.py` 新增 `site_tx_power_dbm` 逐站发射功率校验；`tools/exchange_road_evidence.py` 强制同功率导出并在 `review` 独立重算校验 `total_outage_s`；`tools/prepare_mapped_corridor.py` 支持仓库根目录以外的输出路径。新增单测 `backend/tests/test_review_and_exchange.py`。
- 修补主线细节：`frontend/src/RoadCorridor3D.tsx` 将 `THREE.GridHelper` 纳入 `disposables` 释放；`docs/research-v10.2-clutter-beam-joint.md` 补全 `OS-CFAR` 未屏蔽零多普勒行与 ±1 速度格容差对 MTI 停放目标残留命中的说明；`docs/research-v10-external-review.md` 扩充为与正式清单逐项对齐的完整回执模板。
- 重建 V10.0 候选送审包与外层补证转发包（保留原 V10.0 全部 `evidence/*` 原始数据不变，仅合入 `vite 8.4.4`、工具边界修补与完整回执模板）：新候选包 SHA-256 为 `b58ad1b919d156d028efdaacb0b434bc141daf0e61070e645d109855a2c67b0d`（210/210 校验通过），外层转发包 `SHA256SUMS.txt` 改用 UTF-8 BOM 并更新两份清单（补齐 `-Encoding UTF8`、跨平台 CRLF/LF 说明、V7 六文件哈希命令、V7 本机时间戳边界及 V10.0/V10.2 版本分离注记），新外层转发包 SHA-256 为 `68f97669072f64224f382d485ce128dd375339b40aa94f70160edc38a05f0b28`。
- 实测验证：主仓库 `pip check`、Ruff、后端单测 **41/41**、`npm audit`（0 漏洞）、Vite 8.4.4 构建（286 ms）与 Chrome CPU 回归 **11/11**（3 项 CUDA 按配置跳过）全部通过；新转发包在干净目录实测通过 PowerShell 5.1 默认与 `-Encoding UTF8` 双重哈希校验、候选包 210/210 校验、Bern CSV `total_outage_s` 重算、West Oakland 归档哈希保持 `a5a19dfa...`、以及符号链接路径下 `npm audit`（0 漏洞）与生产构建（328 ms）。

## 研究 V10.2 审计修复 · 2026-12-20

- Bern 3D 动态视线更新后重算包围球，继续复用顶点与线长缓冲区。新增断网浏览器回归，在俯视局部放大后切换到第 37 个样本，核对实际提交的视线绘制。该场景在旧代码上因视线未提交而失败，修复后通过。
- V10.2 将 `0.66%–1.33%` 明确标为完整仿真的零多普勒功率占比，并说明运动目标回波与噪声均可能产生泄漏。README 和 CHANGELOG 区分软件 v7.0 与研究 V10.2。
- 本地 `npm.cmd run build` 通过，Chrome `npm.cmd test` 的 CPU 回归 11 项通过、3 项 CUDA 用例按配置跳过，RTX 4060 CUDA 回归 14/14 通过。`pip check`、Ruff 和后端单测 38/38 通过。使用 `backend.verify_road_joint` 在系统临时目录复算 West Oakland 和程序化路口，两份结果与归档逐字节相同，SHA-256 分别保持 `a5a19dfa6267acd97deb4fb038bb4caf6014638e1acd392b46c65488922ac732` 和 `c3d23a84f4e6f16d72661e9457ad6f6a4f2876219d02a2c0464f2f6f7ad989de`。
- 审计修复提交 [c445196](https://github.com/Ryan-2727/RadioTwin-6G/commit/c44519640251520d4b476978eec8394fb4c798e7) 已推送至 `origin/main`，该提交触发的 **CPU checks #9 通过**。实跑日志显示 `pip check`、Ruff、后端单测 **38/38**、两条道路复算、West Oakland CSV 交换和 Vite 8.4.4 构建均通过。Chrome 回归 **11 通过、0 失败、3 项 CUDA 用例按配置跳过**，包含新增裁剪断言的 Bern 离线回归通过。[CPU checks #9 实际日志](https://github.com/Ryan-2727/RadioTwin-6G/actions/runs/50619773219/job/156194531586)

## OSM 走廊 Three.js 三维视口 · 2026-12-20

- 新增 `frontend/src/RoadCorridor3D.tsx` 并在 `RoadJointMap.tsx` 接入 `2D ENU / 3D scene` 切换及 `Perspective / Top / Reset camera` 视角控制。按与工作台一致的 ENU 映射 `[E, N, U] → (E, U, -N)` 拉伸本地 SHA-256 校验通过的 OSM 建筑高度（`height_m`），联动渲染路侧基站 A/B 立杆、轨迹点覆盖状态、3D 车辆/停放目标与实时视距/遮挡连线，全程断网 `/api/` 请求为 0。
- `npm.cmd run build`（Vite 8.4.4，254 ms）通过，RTX 4060 全量 Chrome 浏览器回归 **14/14 通过**（覆盖 Bern 136 栋 3D 建筑切换、390 px 无溢出与断网回读），实景截图归档至 `docs/workstation-v7.0-offline-osm-3d.png`。

## OSM 24 GHz RT 静态杂波与 2×2 波束联合基准 · 2026-12-20

- 在 `backend/mapped_corridor.py` 新增 `trace_corridor_clutter`（24 GHz 同址一次镜面反射静态杂波），新建 `backend/verify_road_clutter_beam.py` 与 CPU 单测 `backend/tests/test_road_clutter_beam.py`，在同一随机种子下对照 clean、RT 静态杂波、复域 MTI+遮蔽 CA-CFAR 及 2×2 五码字波束+Hann/MTI/OS-CFAR/插值四条件，并拆分报告运动车与停放目标命中率。
- RTX 4060（`cuda_ad_mono_polarized`）实算 Zürich（站 0/1 各 2 条 24 GHz 静态径）与 Martigny（站 0/1 各 4 条静态径），CPU 回放均与 CUDA 实算逐字节一致。Zürich B 通信覆盖由 31/37 恢复至 37/37、运动车距离 MAE 由 2.673 m 降至 0.108 m；Martigny B 通信覆盖由 25/37 恢复至 28/37、可见车距 MAE 由 2.975 m 降至 0.093 m。Ruff 与后端单测 38/38 通过。[实验与复算](docs/research-v10.2-clutter-beam-joint.md)

## CUDA 工作台回归 · 2026-12-20

- 扩展 `.github/workflows/cpu-checks.yml`：Ruff 覆盖 `backend tools`，补齐 `backend.verify_road_joint`（West Oakland / 程序化路口）复算与 `tools/exchange_road_evidence.py` CSV 交换核验。
- 更新 `CHANGELOG.md`（补齐 `7.0.0` 与 `Research V10.1` 条目）、`README.md` 并归档经目视复核的 Bern OSM 建筑叠加实图 `docs/workstation-v7.0-offline-osm.png`。
- 本地完整复跑 CI 命令（`pip check`、Ruff、36/36 单测、ISAC/道路/CSV 复算）、`npm audit`（0 漏洞）、Vite 8.4.4 生产构建，以及 RTX 4060 `RADIO_TEST_RT=1` 全量 Chrome 浏览器回归 **14/14 通过**（0 跳过、0 失败）。

## Vite 安全更新与道路批量续跑 · 2026-12-20

- Vite 精确锁定至 `8.4.4`，项目缓存通过 `npm.cmd ci --offline --cache ../.npm-cache` 复装，`npm.cmd audit` 报告 0 个漏洞，生产构建通过。Chrome CPU 回归通过 11 项，按配置跳过 3 项 CUDA 用例。Ruff 与后端单测 36/36 通过。
- `tools/run_road_batch.py` 原子写入联合结果和批次状态，按研究清单、配置、部署与产物的 SHA-256 校验续跑。V4.0 Oakland、Bern 在 CPU 归档回放与 RTX 4060 CUDA 追踪中各有 2/2 份结果与单跑逐字节相同。故意缺失 Bern 部署时保存失败并退出，补齐后仅运行 Bern，再次启动时两场景均跳过。单测另覆盖中断、产物篡改修复，以及研究清单或配置变更拒绝。待协调者独立复核。

## Offline 道路联合回读 · 2026-12-20

- 新增等比例 ENU（m）道路视口、站位焦点与逐样本覆盖/视距联动，以及以时间（s）为横轴的双站 SNR（dB）曲线。缺链路处留空，原联合结果校验原样保留。OSM 叠加仅绘制通过本地 SHA-256、数据集、坐标轴和站位一致性校验的地图。
- `npm.cmd run build` 通过。Chrome CPU 测试 11 通过、0 失败、3 项 CUDA 用例按配置跳过。断网回读四类场景，Bern 核对 136 个建筑轮廓、拒绝 Zürich 地图和非法 JSON，桌面 1440 px 与窄屏 390 px 均无页面横向溢出，`/api/` 请求为 0。截图见 `frontend/test-results/road-joint-bern-overlay-desktop.png` 和 `frontend/test-results/road-joint-bern-overlay-mobile.png`，待协调者独立审查。

## 研究 V10.1 道路增强 · 2026-12-20

- 核对 10 份本地结果及回放记录的 SHA-256。CPU 回放中，Hann＋OS-CFAR＋峰值插值令 Zürich 和 Martigny 基线站检出均从 66/74 增至 74/74。已归档的 CUDA 阵列结果中，候选站固定 0° 到五码字选优的覆盖分别为 31/37 → 37/37、25/37 → 28/37。历史回放记录中 16/16 份不同内容的归档逐字节一致。本轮 Ruff 和后端单测 32/32 通过。[实验记录](docs/research-v10.1-road-enhancements.md)

## 研究 V10.0 本地候选 · 2026-12-19

沿研究路线补齐了本地可执行的地图留出、冻结决策、交换和恢复材料。研究 V3.0 的独立复核和签收尚待归档，V9.0 需外部团队完成新课题，V9.1 需实际维护接手人独立执行，V10.0 正式验收仍待这些证据。[候选成果及复算](docs/research-v10-candidate.md)

- V4.0 在 Oakland 7th Street 开发组和 Bern Marktgasse 留出组实算。Bern 覆盖 10/37 → 37/37，检出 10/74 → 65/74；Oakland 覆盖已满。V6.0 另在 Zürich Limmatquai 留出实算，覆盖持平、检出 66/74 → 63/74。逐场景报告保留缺链路、按基线遮挡分层和空间分块敏感性范围。
- V5.x 另建 Windows CPU 环境，用锁定依赖复算三条路，输出均与原 CUDA 联合记录逐字节一致。地理隔离检查拒绝同源副本和近邻走廊；独立 CUDA 安装待补。
- V7.0 在获取 Basel 和 Martigny 数据前各自留档决策。Basel 触发几何弃权。保留基线方案在 Martigny 的覆盖和检出分别为 37/37 和 66/74，候选为 28/37 和 39/74。
- V8.0 从 Bern 的 CSV 复算复信道探针、覆盖、检出及两项 MAE，错单位被拒绝。V9.1 本地旧包、当前实现、恢复旧包的 West Oakland 输出 SHA-256 相同。新图和旧记录均可从工作台断网回读。前端生产构建和 CUDA 浏览器 14/14 通过。
- 2026-12-20 整理正式送审操作清单 `artifacts/research-v10.0/RadioTwin-6G-V10.0-正式验收操作清单.md`。从同一候选 ZIP 在独立目录实跑清单中的 CPU 复算、CSV 核对及旧版安装、格式迁移和回退。三份道路复算和三次 West Oakland 历史回放均与归档逐字节一致。前端构建、Offline 浏览器回读和 Bern 地图重新导入通过。外部实跑与负责人签收待回执。
- 2026-12-20 验证人葛丰源（本地 AI 代理协助执行命令与核对）依据验收操作清单在独立目录 `artifacts/research-v10.0/acceptance-run-2026-12-20/` 完整复验候选包（ZIP SHA-256 `04C1EBA5...F9BA33`，210/210 文件校验通过）。干净 CPU 复算（Bern/Zürich/Martigny 与 v4/v6/v7 评分）、V7 冻结与 Basel 弃权哈希链、独立 `.venv-rt` CUDA 重算 Zürich（`cuda_ad_mono_polarized`，部署与联合结果均逐字节一致）、Bern CSV 交换与 120 kHz 复信道探针、前端构建与 Chrome 159 Offline 断网回读截图、28/28 后端单测、嵌套 `previous-review.zip` V3.0 双案例、V9.0 卢塞恩新道路端到端技术演练（`way 24751258`，CUDA 与平台 CPU 回放一致）及 V9.1 旧版/升级/迁移/回退三次 West Oakland 复算（均为 `A5A19DFA...`）均通过。按第 4 节签收判据，技术复验全部通过，但因缺少外部独立团队 V9.0 回执、独立维护接手人 V9.1 回执及外部人工 V3.0/V10.0 复核签收，正式签收结论仍为「退回补证」，详见 `artifacts/research-v10.0/acceptance-run-2026-12-20/V10.0-验收实测与签收审阅报告.md`。

## 研究 V3.1–V3.3 本地候选 · 2026-12-19

按阶段完成本地构建、实算和复核材料。V3.0 的独立复核回执及负责人验收仍待归档，V3.1–V3.3 结果保留为本地候选。现有工作台为软件 v7.0。

- V3.1 冻结自由空间、程序化路口和 West Oakland 三案例，共用 `backend.verify_road_joint`。CPU 复算、两次实际 CUDA 重跑及图表重建完成。解析 100 m 单程时延为 333.564095 ns，距离与径向速度估计在半栅格范围内。两次 RT 的逐径时延和 SNR 差为 0，历史联合结果仍逐字节一致。[固定基准](docs/research-v3.1-benchmark.md)
- V3.2 实际 CUDA 复算北向 −1、0、+1 m 三种轨迹。零偏移逐字节恢复归档，三个试验中的几何直达时延方向及量级核对通过。原候选站 B 三组均通过覆盖和检出门槛，命中目标的距离和速度 MAE 均较高。[轨迹敏感性](docs/research-v3.2-trajectory-sensitivity.md)
- V3.3 比较三个固定站位，各跑三组相同轨迹。东南边缘最差组覆盖提升 39.13 个百分点，最小检出改善 15.22 个百分点。西侧对照虽然每组覆盖改善 8.70 个百分点，三组均违反感知约束。[站位对照](docs/research-v3.3-site-robustness.md)
- `pip check`、Ruff、27 项 Python 单测、`verify_isac_v7`、现有 CUDA 交通数值验证和前端生产构建通过。Chrome CPU 为 11 通过、3 项 CUDA 用例按设计跳过，CUDA 为 14/14。390 px 断网回读覆盖三类来源，核对摘要、末尾样本和来源混淆拒绝，API 请求为零。Windows CPU/CUDA 日志和原始记录位于 `artifacts/research-v3.1/`、`artifacts/research-v3.2/` 和 `artifacts/research-v3.3/`。
- V4.0 待核对前置阶段复核，并取得第二条地理独立、可复算和分发的真实地图道路及留出轨迹。按路线图在留出求解前固定策略、站位选择和判据。

## 研究 V3.0 双案例入口 · 2026-12-12

状态为 `ready_for_review`。按负责人 2026-12-12 的明确指示推进本地实现。`backend.verify_road_joint` 用同一命令运行 West Oakland 和程序化路口，读取归档或实际执行 Sionna RT，复用 OFDM 感知、统计、导出和离线回读。工作台版本为 v7.0。[复算步骤、参数及数据许可](docs/research-v3.0-two-case.md)

- RTX 4060 Laptop GPU 上实际重跑两例，`tools/review_research_result.py` 从逐径 CIR、候选和真值复算。West Oakland 照旧生成 31/38 与 38/38 的覆盖、50/76 与 72/76 的检出。新逐径输出和 V2.0 联合结果均与原归档逐字节一致。程序化路口两站的覆盖为 14/23 与 17/23，检出为 25/46 与 32/46，中断时长为 4.8 s 与 3.0 s。命中目标的距离及速度 MAE 同时上升，详见[实验记录](docs/research-v3.0-two-case.md#本地结果)。
- 程序化路口的 CPU 复算与 CUDA 重复运行均生成相同的联合结果，逐径 CUDA 复算也与归档逐字节相同。46 个站位与采样配对的直射状态都与几何一致，95 条路径的最大绝对时延偏差为 0.000043 ns。`backend.verify_rt`、`backend.verify_traffic` 及 `backend.verify_experiments` 通过。
- `pip check`、Ruff、Python 单测（26/26）、前端生产构建和 CPU 浏览器回归（11 项通过、3 项 CUDA 用例按设计跳过）通过，CUDA 浏览器 14/14 通过。Chrome 在 390 px 断网回读两例时核对了场景来源、覆盖、检出、中断时长和末尾样本，零 API 请求。
- 另在干净 Windows 目录用锁定依赖从本地缓存复装 CPU 和前端环境，复算两例结果与归档逐字节相同，Python 单测、生产构建和双案例离线回读均通过。待独立复核者复跑两例，并由负责人验收 V3.0。复核包、运行日志和本地证据在 `artifacts/research-v3.0/`。
- 负责人确认 V3.0 尚待独立复核。已重新校验送审 ZIP 内的 135 项文件哈希，并在同目录添加 `V3.0-独立复核与验收表.md`，供复核人填写实际记录和负责人签收。包的 SHA-256 为 `61cd4e258e726f37bdfa8832b78c8e74158c221b84c1c9bed67ca54a747cd19a`。

## 研究 V2.0 交接预验 · 2026-12-12

状态为 `ready_for_review`。本地与跟踪的 `origin/main` 以 `ebc1c83` 为基线，工作台版本为 v7.0。原复核包使用软件 6.0.0，包内 119 个清单文件哈希均通过，随包长期路线图与原件 SHA-256 相同。

- 从复核 ZIP 重新解压，用 Windows 11、Python 3.11.8 和本地 wheel 缓存复装锁定的 CPU 依赖。`pip check`、`python -m unittest discover -s backend/tests -v`（14/14）及 `python -m backend.verify_road_joint --config examples/west-oakland/joint.json --output <文件>` 通过。当前仓库基线也复跑了联合实验。三次联合结果（复核包 CPU、复核包 CUDA 链路、当前仓库 CPU）均与归档逐字节相同，SHA-256 为 `a5a19dfa6267acd97deb4fb038bb4caf6014638e1acd392b46c65488922ac732`。
- 用项目 `.venv-rt` 从原始 West Oakland 几何实算 `backend.verify_road_deployment`。RTX 4060 Laptop GPU、驱动 610.88、Sionna RT 2.2.1、Mitsuba 3.9.1、Dr.Jit 1.5.0，后端为 `cuda_ad_mono_polarized`。生成 198 条路径，逐径记录与部署归档逐字节相同。联合实验的通信和感知仍分别使用 3 GHz RT 和 24 GHz 解析回波，求解种子为 42，OFDM 配置种子为 20261203。
- `python -I tools/review_research_result.py` 从原始 CIR 和导出数据复算。A/B 两站覆盖为 31/38 和 38/38，累计中断为 1.608 s 和 0 s，目标检出为 50/76 和 72/76，距离 MAE 为 2.248 m 和 2.625 m，径向速度 MAE 为 0.158 m/s 和 0.152 m/s。结论适用于 West Oakland 历史地图上的仿真轨迹。
- 复核包前端用 Node 24.15.0 完成 `npm.cmd ci --offline`、`npm.cmd run build`。Chrome 158.0.8127.109 在 Vite 生产预览下 CPU 浏览器回归 10 项通过、3 项 CUDA 用例按设计跳过，同一套用例启用实际 CUDA 后 13/13 通过。390 px 断网回读核对了 CPU 与 CUDA 两份新导出的文件、摘要和第 1、19、38 个采样点，零 API 请求。命令、日志、导出和截图在本地 `artifacts/research-review/v2-preflight-2026-12-12/`。
- 项目负责人在对话中确认 West Oakland 开发路段的通感仿真验收通过，提供的复核依据为 gefengyuan、2026-12-12，并指示继续研究 V3.0。负责人确认已记录，独立复核的原始回执和日志仍待归档。[复核及签收项](docs/research-review.md#复核和签收记录)
- 按负责人委托，V3.0 的第二案例选用仓库现有程序化路口及车道，用于检查同一实验流程能否在两类场景中复算单站站位变化对沿线通信覆盖和目标检出的影响。后续真实道路留出仍按长期路线相应阶段验收。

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
