# RadioTwin-6G 研究 V10.0 外部团队与维护接手回执

> 请结合随附《RadioTwin-6G 研究 V10.0 正式验收操作清单》与《退回补证转发清单》逐项填写，并附实际日志、输出与截图。参考哈希以 Windows PowerShell 5.1 / CRLF 口径生成；Linux/macOS 复核请保留本机 SHA-256 并以 `tools/review_research_result.py` 数值零差为准。

## 一、外部团队回执（V5.0 / V6.0 / V7.0 / V8.0 / V9.0）

由未参与核心实现的外部团队填写，对应交回目录 `acceptance-out/external/`。

| 核验项目 | 实际记录 |
| --- | --- |
| 团队、成员标识、角色、日期及是否参与过核心实现 | 待填写 |
| 候选 ZIP 文件名、SHA-256 及 `SHA256SUMS.txt`（210 项）核验状态 | 待填写 |
| 运行环境（OS、CPU/GPU、驱动、Python、NumPy、Node、浏览器、实际 RT 后端） | 待填写 |
| 干净环境安装日志与锁定依赖文件（`commands.log`、`python-dependencies.txt`） | 待填写 |
| V5.0 Bern 复算（覆盖、检出、输出 SHA-256、与归档差异及 `v4-score.json`） | 待填写 |
| V6.0 Zürich 整路留出复算（覆盖、检出、输出 SHA-256、与归档差异及 `v6-score.json`） | 待填写 |
| V7.0 Martigny 冻结后评估（覆盖、检出、输出 SHA-256、`v7-score.json`、冻结决策/地图/protocol 及 Basel 弃权哈希核对） | 待填写 |
| V8.0 Bern CSV 交换复算（`bern-csv/`、`bern-csv-review.json`、覆盖/中断/检出/两项 MAE 与 120 kHz CFR 探针） | 待填写 |
| 工作台 Offline 断网回读（Node 与浏览器版本、Bern / Zürich 截图文件名、0 API 与 0 报错核验） | 待填写 |
| 独立 CUDA 复验范围（实际重跑 Zürich 逐径/联合对照、仅核对归档或未核验） | 待填写 |
| V9.0 自选新课题（课题目标、原始数据来源与许可、共享范围、输入与配置 SHA-256、基线/对照与判据） | 待填写 |
| V9.0 新课题实跑输出与独立复算结论（逐径/联合 JSON、复算摘要、负结果或弃权说明、所需帮助） | 待填写 |
| V9.0 平台团队同输入复跑对照证据（文件路径、哈希与偏差说明） | 待填写 |
| V3.0 嵌套旧包双案例复核索引（如由本团队一并承担，附 `V3.0-独立复核与验收表.md` 链接） | 待填写 |
| 总体差异、适用容差、结论及签名/可追溯标识 | 待填写 |

## 二、实际维护接手人回执（V9.1 安装、迁移与回退）

由实际维护接手人在独立目录执行，对应交回目录 `acceptance-out/maintainer/`（回传无需包含 `.venv`、依赖目录或完整解压源码）。

| 核验项目 | 实际记录 |
| --- | --- |
| 实际接手人标识、日期、长期维护联系方式 | 待填写 |
| 接手职责、可维护入口与适用范围 | 待填写 |
| 旧版嵌套包（`previous-review.zip`）与候选包 SHA-256、软件版本、依赖与数据版本索引 | 待填写 |
| 安装、迁移与回退日志（`commands.log`）及退出状态 | 待填写 |
| West Oakland 三次输出哈希（`old.json`、`current.json`、`restored.json` 与 `result-hashes.csv`） | 待填写 |
| CSV 迁移复算（`migrated-west-oakland/`、`migration-review.json`、`run_id`、`deployment_sha256`、`source_result_sha256`、`total_outage_s`） | 待填写 |
| 可定位恢复路径、实际恢复结论、差异、适用容差、已知限制与待补跑项 | 待填写 |

## 三、项目负责人最终签收索引

| 签收项 | 实际记录 |
| --- | --- |
| 外部复核、V9.0 新课题、V9.1 接手及 V3.0 签收材料索引 | 待填写 |
| 负责人标识、日期、审批范围、结论（通过／退回补证）与发布授权 | 待填写 |
