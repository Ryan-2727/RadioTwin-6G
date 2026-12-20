# 研究 V10.3 · `6G-ISAC-Lab` 高动态时域 ICI、距离走动与两径遮挡集成

2026-12-20 在 Windows 11（Build 22631）、Python 3.11.8、NumPy 2.4.6 本地 CPU 环境实测。本阶段将姊妹科研仓库 [6G-ISAC-Lab](https://github.com/Ryan-2727/6G-ISAC-Lab) Phase 5（提交 `02272eb`）独立验证的高动态与多径算法接入 `RadioTwin-6G`，所有既有的 V2.0–V10.2 默认接口、API 契约与归档哈希保持零改动。

## 物理模型与代码对应

- **新增模块**：[backend/isac_high_mobility.py](../backend/isac_high_mobility.py)（算子）、[backend/verify_road_high_mobility.py](../backend/verify_road_high_mobility.py)（速度扫描与 OSM 走廊基准）、[backend/tests/test_isac_high_mobility.py](../backend/tests/test_isac_high_mobility.py)（6 项单元测试）。
- **波形与坐标约定**：沿用 `RadioTwin-6G` 24 GHz、`256 × 128` 共享帧（$\Delta f = 120\ \text{kHz}$、$T_{\mathrm{cp}} = 2.083\ \mu\text{s}$、$T_{\mathrm{sym}} = 10.417\ \mu\text{s}$、观测时长 $T_{\mathrm{obs}} = 2.667\ \text{ms}$、距离格 $\Delta R = 9.759\ \text{m}$、速度格 $\Delta v = 2.342\ \text{m/s}$、正速度表示接近）。
- **时域 ICI 与帧内距离走动**：在 CP 保护范围内逐采样评估滞后时刻 $\tau(t) = 2R_0/c - (2v/c)t$ 的有效样点并施加连续载波多普勒相位 $\exp(j2\pi f_D t)$，通过酉 FFT 返回频域接收栅格。解析 ICI 功率占比为 $1 - |c_0(\varepsilon)|^2$，其中 $\varepsilon = 2v / (\lambda \Delta f)$，$c_0(\varepsilon) = e^{j\pi\varepsilon(N-1)/N}\operatorname{sinc}(\varepsilon)/\operatorname{sinc}(\varepsilon/N)$。
- **两径 LOS/NLOS 遮挡模型**：在冻结 OSM 建筑直达可见性判定基础上，直达径被建筑遮挡时省略直达分量，仅保留超额时延 3 样点（$+29.277\ \text{m}$）、复抽头 $0.35 + 0.20j$、反号径向速度的副径回波，用于检验 NLOS 场景下的副径误锁风险。

## 一、24 GHz 高速扫描对照（`R = 80 m`，`SNR = -18 dB`，32 试验，种子 `20261220`）

| 径向速度 (m/s) | 归一化多普勒 $\varepsilon_s$ | 解析 ICI (%) | 实测 ICI (%) | 帧内距离漂移 (m) | 洁净峰损耗 ICI / 走动 (dB) | 三模型命中（频域/ICI/走动） |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.0 | 0.0000 | 0.000 | 0.000 | 0.0000 | 0.000 / 0.000 | 32 / 32 / 32 |
| 10.0 | 0.0133 | 0.059 | 0.058 | −0.0266 | 0.003 / 0.006 | 32 / 32 / 32 |
| 35.0 | 0.0467 | 0.715 | 0.715 | −0.0933 | 0.031 / −0.004 | 32 / 32 / 32 |
| 60.0 | 0.0801 | 2.091 | 2.088 | −0.1599 | 0.089 / −0.055 | 32 / 32 / 32 |
| 80.0 | 0.1067 | 3.692 | 3.688 | −0.2132 | 0.164 / 0.154 | 32 / 32 / 32 |
| 120.0 | 0.1601 | 8.154 | 8.145 | −0.3197 | 0.371 / 0.399 | 32 / 32 / 32 |

- **物理解释**：在既有 V2.0–V10.2 城区车速（10 m/s）下，感知 ICI 占比仅 **0.058%**、峰损耗不足 0.006 dB，量化验证了旧频域近似在低速场景的适用性；当车速升至 60–120 m/s（高速通道／高铁）时，ICI 增至 **2.09%–8.15%**（与解析公式相对差 <0.11%）。35 与 60 m/s 处 `loss_walk` 微负系 80 m 原始目标偏离第 8 格（78.07 m）+1.93 m，接近漂移使中点距离略靠近栅格中心所致。

## 二、冻结 OSM 走廊高速与两径遮挡对照（`Hann + OS-CFAR`）

| 走廊与站位 | 车速 | 可见 / 遮挡样本 | `frequency_approx` 命中 / 遮挡误锁 | `time_domain_range_walk` 命中 / 遮挡误锁 | `two_path_nlos_aware` 命中 / 遮挡误锁 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Zürich A / B | 10 m/s | 37 / 0 | 37 / 0（两站同） | 37 / 0（两站同） | 37 / 0（两站同） |
| Zürich A / B | 60 m/s | 37 / 0 | 37 / 0（两站同） | 37 / 0（两站同） | 37 / 0（两站同） |
| Martigny A | 10 / 60 m/s | 37 / 0 | 37 / 0 | 37 / 0 | 37 / 0 |
| Martigny B | 10 m/s | 8 / 29 | 8 / 1 | 8 / 1 | 8 / **29** |
| Martigny B | 60 m/s | 8 / 29 | 8 / 0 | 8 / 0 | 8 / **29** |

- **结论与局限**：在 Martigny B 站 29 个 OSM 建筑直达遮挡点上，一旦存在相对强度 $0.35+0.20j$ 的副径反射，单站 CFAR 检测器在 10 m/s 和 60 m/s 下均出现 **29/29 次副径误锁**（上报 $+29.28\ \text{m}$ 距离偏差及反号速度）。本模型副径采用固定抽头与经验超额时延，尚未接入实际 24 GHz 多跳 RT 车体散射或实测校准，结论适用于理想化固定双抽头对照。

## 复现命令

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv\Scripts\python.exe -m backend.verify_road_high_mobility --config examples/research-v4.0/martigny/joint.json --output artifacts/research-v10.3/martigny-high-mobility.json
.\.venv\Scripts\python.exe -m backend.verify_road_high_mobility --config examples/research-v4.0/zurich-west/joint.json --output artifacts/research-v10.3/zurich-west-high-mobility.json
```

实测输出归档于 Git 忽略的 `artifacts/research-v10.3/`（`martigny-high-mobility.json` SHA-256 `8e75ce9b...`，`zurich-west-high-mobility.json` SHA-256 `a6d82e8e...`）。
