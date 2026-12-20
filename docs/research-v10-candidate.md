# RadioTwin-6G 研究 V10.0 本地候选及复核入口

软件工作台版本为 7.0。研究候选包含可分发的真实地图仿真、留出对照、冻结后评估、CSV 复算和本地回退演练。阶段独立验收及外部团队记录待提供。

## V4.0 与 V6.0 道路留出证据

使用[同一冻结协议](../examples/research-v4.0/protocol.json)，站 A 在轨迹约 20% 处的左侧，站 B 在 50% 处的右侧。两站分别从 12、10、8 m 三个横向偏移中选择第一个满足建筑避让的点，站高均为 6 m，每个方案只使用一站及 30 dBm。覆盖门槛为 5 dB，改善判据为覆盖至少增加 5 个百分点，且感知检出下降不超过 5 个百分点。108 m 合成轨迹以 3 m 步长采样，车速为 10 m/s。通信采用 3 GHz Sionna RT，感知采用既有 24 GHz 解析 OFDM；记录范围为几何驱动仿真。

| 道路与角色 | 覆盖 A → B | 检出 A → B | 达标 |
| --- | --- | --- | --- |
| Oakland 7th Street，开发 | 37/37 → 37/37 | 64/74 → 64/74 | 否，基线覆盖已满 |
| Bern Marktgasse，V4.0 留出 | 10/37 → 37/37 | 10/74 → 65/74 | 是 |
| Zürich Limmatquai，V6.0 新留出 | 37/37 → 37/37 | 66/74 → 63/74 | 否 |

V4.0 仅在 Bern 留出观察到两个指标同时提升。V6.0 的 Zürich 结果表明这项固定策略在本次另一个留出场景达不到改善判据。逐场景报告保留缺链路计数、基线视距与遮挡分组，以及逐一删除三个连续空间块后配对差值的范围。该范围描述对取样路段的敏感性。

地图贡献归属 OpenStreetMap contributors，数据遵循 ODbL 1.0。Oakland 沿用历史快照，Bern、Zürich、Basel 和 Martigny 取自 Swiss Overpass。原始响应、几何、导入参数、输入哈希与排除的建筑编号可追溯。XML 适配器使用独立闭合建筑 way 的轮廓，沿用已有凸包与高度规则，无法推断的高度取 9 m。合成交通轨迹、单次镜面反射、统一材料以及未建模的动态遮挡限制结果适用范围。[OpenStreetMap 数据许可](https://www.openstreetmap.org/copyright) · [Swiss Overpass](https://overpass.osm.ch/)

## V5.x 本地复现与留出隔离

项目包含锁定的 [CPU 依赖](../backend/requirements.txt) 与 [CUDA 依赖](../backend/requirements-rt.txt)。在同一 Windows 主机上另建隔离 CPU 环境，从本地 wheel 缓存重装后复算 Oakland、Bern、Zürich，联合输出与原 RTX 4060 仿真归档逐字节一致。实际 RT 验证使用本机 `cuda_ad_mono_polarized`。第二套独立 CUDA 安装和外部复核仍待完成。

留出检查校验配置与地图原始哈希，拒绝重复源、重复身份及 1 km 内的走廊原点。Bern 在 V4.0 留出，在 V6.0 清单中标为已使用的数据；Zürich 单独保留到 V6.0。Basel 和 Martigny 的边界在各自前瞻决策中确定。

从仓库根目录使用对应环境，先参照 [基准说明](research-v3.1-benchmark.md) 准备依赖，再任选同一清单中的场景。每个研究阶段的归档均可直接读作逐径输入。

```powershell
.\.venv-rt\Scripts\python.exe -m backend.verify_road_joint --config examples/research-v4.0/bern/joint.json --deployment-output bern-deployment.json --output bern-joint.json
.\.venv\Scripts\python.exe -m backend.verify_road_joint --config examples/research-v4.0/bern/joint.json --deployment bern-deployment.json --output bern-replay.json
.\.venv\Scripts\python.exe -I tools/review_research_result.py bern-replay.json bern-deployment.json
```

复核包内 `evidence/v4`、`evidence/v6` 和 `evidence/v7` 保存同口径逐径和联合文件。评分命令可从原始数据重建报告。

```powershell
python tools/score_mapped_study.py examples/research-v4.0/study.json evidence/v4 v4-recomputed.json
python tools/score_mapped_study.py examples/research-v4.0/three-road-study.json evidence/v6 v6-recomputed.json
python tools/score_mapped_study.py examples/research-v4.0/prospective-study.json evidence/v7 v7-recomputed.json
```

## V7.0 冻结后评估

推荐规则要求候选站在全部既有道路通过覆盖和检出判据，否则保留 A。现有数据触发保留 A。Basel 的新地图取得后触发几何弃权，按冻结规则保留默认方案并记录无法完成对照。随后单独锁定 Martigny 的查询边界和三个按序候选锚点，下载新输入后从第一个几何合格点复算。

Martigny 的 A/B 覆盖为 37/37 与 28/37，目标检出为 66/74 与 39/74。若使用 B，会减少 24.32 个百分点覆盖和 36.49 个百分点检出。冻结方案选择的站 A 与事后满足约束的最佳方案相同。本次前瞻证据来自同一研究团队的预先留档与后续数据采集。

## V8.0 交换与复算

[交换工具](../tools/exchange_road_evidence.py) 将一次实验导出为 `metadata.json`、`samples.csv`、`paths.csv`、`targets.csv`。按 `side` 和 `sample` 关联行。坐标为 ENU 米，时间用秒，延迟用 ns，载频及复信道探针频偏用 Hz，路径系数用实部、虚部表示。`paths.csv` 允许同一位置有多条路径。无链路的 SNR 与未匹配目标估计留空。元数据保存版本、求解模式、输入哈希和 CSV 哈希。

```powershell
python tools/exchange_road_evidence.py export evidence/v4/bern-joint.json evidence/v4/bern-deployment.json bern-csv
python tools/exchange_road_evidence.py review bern-csv
```

Bern 样例从 CSV 重建了 120 kHz 处的复信道探针、覆盖、目标检出以及距离与径向速度 MAE。浏览器 Offline 读取了对应的联合 JSON。复算检查会拒绝未知版本、错配单位和表文件哈希失配。

## V9.x 与 V10.0 正式验收

- V9.0 需要一支未参与核心实现的外部团队选择新课题，保留数据许可、独立运行日志、结果、遇到的问题和复核结论。包内入口与数据字典可用于发起交接。
- V9.1 本地已执行旧包、当前实现、恢复旧包的 West Oakland CPU 回放，三份结果逐字节相同。仍需实际维护接手人独立演练，记录依赖、历史恢复、升级及回退结果。
- V10.0 验收需将外部课题、独立复核、维护交接和负责人结论归档。当前包可审查代码、基准、候选结果与恢复路径，正式状态待验收。

[外部团队与维护接手回执](research-v10-external-review.md)可直接随候选包分发。
