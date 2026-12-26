# Implementation and verification status

本文件记录当前工作台、研究实验及验证证据。软件发布历史见 [CHANGELOG](CHANGELOG.md)，分阶段要求见 [开发路线图](plan.md)，详细模型与数据见 [研究方法](docs/research-methodology.md)。

## Current state

| 范围 | 状态 | 验证或复现入口 |
| --- | --- | --- |
| 软件 v7.0 | 本地运行、CPU 与 CUDA 回归通过 | [操作指南](docs/demo.md) · [v7.0 数值验证](docs/v7.0-verification.md) |
| 研究 V1.1–V3.3 | 数值基线、程序化道路与 West Oakland 对照 | [三案例基准](docs/research-v3.1-benchmark.md) |
| 研究 V4.0–V10.0 | 四条 OSM 道路、冻结站位比较、CSV 交换及本地升级回退复验 | [站位研究](docs/research-v10-candidate.md) |
| 研究 V10.1–V10.3 | 阵列、杂波和高动态对照已在本机验证 | [实验数据](data/road-benchmarks/README.md) |
| 外部验证 | 单团队工程技术复验已完成；异机 CUDA、现场校准、跨组织复验与独立维护移交待完成 | [研究边界](docs/research-methodology.md#研究边界) |

## 2026-12-26 — Research reproducibility and maintenance

- 将四条道路逐径数据、阵列 CFR、24 GHz 杂波、高动态结果、冻结决策和可重建地图的几何输入集中归档。加入统一的文件哈希、CPU 回放、原始指标复算和拒绝异常记录的回归测试。
- 修复 V10.2 阵列摘要校验：逐点从复数信道系数重新核算码本功率、固定波束、选优结果及覆盖；另核对杂波 CIR 的归一化。历史合法数据保持兼容。
- 补充 20 个配对随机种子的检测敏感性，以及 Bern、Martigny 的四组 6 m/12 m 假设建筑高度 CUDA 重新求解。参数、数值结果与原始部署数据见 [研究方法](docs/research-methodology.md) 和 [数据归档](data/road-benchmarks/README.md)。
- 核正阵列几何和 NLOS 指标定义，加入文献、引用入口和当前 CUDA 依赖约束。浏览器测试按功能整理，原有 14 个场景保留。

本机及独立源文件目录复验：重新安装 CPU/前端锁定依赖，47 项后端单测、Ruff、Vite 构建、11 项 CPU 浏览器测试（3 项 CUDA 专用测试按配置跳过）和 14 项 CUDA 浏览器测试通过。四个基础数值验证入口、45 个归档文件哈希、四条道路几何与 Basel 弃权、三个站位评分清单、15 项道路研究复算和 Bern CSV 独立复算通过；10 份历史联合结果逐字节一致，新增种子敏感性 JSON 数值相同（两者换行格式不同），四组建筑高度数据从已归档 CUDA 路径复算。MIT 软件引用文件已通过 CFF 1.2.0 schema 检验。2026-12-26 发布审核通过。

Ubuntu CPU CI #15 中后端单测通过，但 Bern 地图重建出现约 0.69 nm 的跨平台浮点舍入差异。将几何重建绝对容差限定为 `1e-6`（ENU 坐标单位为 m），保留科学结果原有数值容差、离散指标与归档 SHA-256 校验，并加入回归测试。本机 48 项后端单测、Ruff、45 份文件校验与 15 项复算重新通过。

## Historical milestones

| 日期 | 结果 | 证据 |
| --- | --- | --- |
| 2026-12-02 | 软件 v1.0 传播工作台 | [实验参数及结果](docs/experiments/README.md) |
| 2026-12-03 | 软件 v7.0 OFDM、道路感知及可选 RT 耦合 | [模型与验证](docs/isac-v7.0.md) |
| 2026-12-12–19 | 研究 V3.0–V10.0 固定道路基准、站位敏感性、跨城留出和数据交换 | [复现指南](docs/research-review.md) · [站位实验](docs/research-v10-candidate.md) |
| 2026-12-20 | 研究 V10.1 阵列、V10.2 静态杂波与 V10.3 高速 OFDM | [数组与处理](docs/research-v10.1-road-enhancements.md) · [杂波](docs/research-v10.2-clutter-beam-joint.md) · [高动态](docs/research-v10.3-high-mobility-integration.md) |
| 2026-12-26 | README 与实验文档整理；历史提交 `4ad8817` 的 CPU CI 通过 | [CPU checks #14](https://github.com/Ryan-2727/RadioTwin-6G/actions/runs/51925341644) |

更早的逐阶段运行日志、原始验收记录和技术细节保留在 Git 历史及本地研究归档中。
