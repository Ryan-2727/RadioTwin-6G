# RadioTwin-6G 研究结果概览

研究使用程序化道路及 OpenStreetMap（OSM）地图几何，对照站位、阵列波束、静态杂波和移动速度对 3 GHz 通信覆盖与 24 GHz 单站 OFDM 感知的影响。以下为解析计算、RT 仿真及蒙特卡洛对照结果。

## 主要实验结果

| 研究维度 | 场景与控制变量 | 计算或仿真结果 | 复算与证据 |
| --- | --- | --- | --- |
| 解析与 RT 基线（v0.2–v0.3） | 3 GHz、100 m、30 dBm、0 dBi | FSPL `81.990 dB`，接收功率 `−51.990 dBm`，单程时延 `333.564 ns`；空场 CUDA RT 与解析值偏差 ≤ `0.02 dB / 0.02 ns` | [free-space-100m.json](../examples/free-space-100m.json) · [rt-v0.3-verification.json](rt-v0.3-verification.json) |
| 建筑遮挡与扫频（v0.4–v0.5） | 程序化路口 23 点轨迹；3–6 GHz 扫频 | X = 18 → 24 m 直射被遮挡，首达时延 `+96.73 ns`、非相干功率 `−12.22 dB`；3→6 GHz 功率降 `6.021 dB`、首达不变 | [traffic-v0.4-verification.json](traffic-v0.4-verification.json) · [frequency.json](experiments/frequency.json) |
| 道路静态杂波（v6.0） | 23 点道路，32 种子同噪声三条件对照 | X = 18 m（运动目标）：无杂波→有杂波→零多普勒抑制命中 `31 → 0 → 31 / 32`；X = −6 m（近零径向速度）：抑制导致命中 `32 → 0 / 32` | [road-sensing-v6.0.md](road-sensing-v6.0.md) · [v7.0 MTI 扩展](isac-v7.0.md) |
| OSM 跨城留出（V4.0–V7.0） | 冻结协议单站 A/B（30 dBm，SNR ≥ 5 dB） | Bern 覆盖 `10/37 → 37/37`、检出 `10/74 → 65/74`；Zürich 覆盖持平 `37/37`、检出 `66/74 → 63/74`；Martigny 按规则保留 A（若换 B 覆盖 `37/37 → 28/37`、检出 `66/74 → 39/74`）；Basel 无几何合格候选 | [research-v10-candidate.md](research-v10-candidate.md) |
| 24 GHz RT 静态杂波与 2×2 五码字波束（V10.1–V10.2） | Zürich 与 Martigny OSM 走廊，四条件同种子 | Zürich B 通信覆盖 `31/37 → 37/37`，车距 MAE `2.673 → 0.108 m`（命中 `37/37 → 36/37`）；Martigny B 覆盖 `25/37 → 28/37`，车距 MAE `2.975 → 0.093 m`（可见车命中 `8/8 → 7/8`） | [research-v10.2-clutter-beam-joint.md](research-v10.2-clutter-beam-joint.md) · [3D OSM 截图](workstation-v7.0-offline-osm-3d.png) |
| 高动态 ICI、距离走动与两径 NLOS（V10.3） | 24 GHz 速度扫描（0–120 m/s）与 Martigny/Zürich 两径遮挡 | 10 m/s 时 ICI 为 `0.058%`，60–120 m/s 时为 `2.088%–8.145%`；Martigny B 站固定双径模型的 29 个直达遮挡点均存在副径真值容差内的候选（副径预设距离偏移 +29.277 m、反号速度） | [research-v10.3-high-mobility-integration.md](research-v10.3-high-mobility-integration.md) |

V10.2 的 MAE 按各条件命中子集分别统计，比较同时受到检测命中率差异影响。V10.3 的副径误锁来自固定超额时延和复抽头的受控模型。

20 组配对种子重复与 Bern/Martigny 的四组建筑高度 RT 重新求解保持了原有站位达标结论。具体检测变化范围、建筑高度假设比例及复算数据见 [研究方法与敏感性](research-methodology.md#统计与物理敏感性)。

## 复现与验证

- 2026-12-20 的 [V10.3 记录](../PROGRESS.md) 报告 47 项后端单测与 11 项 CPU 浏览器测试通过，同日 V10.2 CUDA 浏览器回归记录为 14 项通过。当前复跑方式见 [README](../README.md#regression-checks) 和 [CPU checks](../.github/workflows/cpu-checks.yml)。
- **离线数据交换与回退**：V8.0 CSV 交换独立重算覆盖、累计中断时长 `total_outage_s`、检出、两项 MAE 与 120 kHz 复信道探针；V9.1 旧/新/回退三次 West Oakland 复算逐字节一致（`a5a19dfa...`）。

## 模型适用范围

- **计算口径**：ENU 坐标系（X 东、Y 北、Z 向上，米制）；通信链路按线性域非相干求和（`P_rx = P_tx · Σ|a_l|²`），单站感知采用往返时延 $\tau = 2R/c$ 与多普勒 $f_D = 2v_r/\lambda$（接近为正）。
- **未核验项**：建筑高度与混凝土材料为理想化或规则推断设定；尚未开展现场测量校准、LLVM CPU 射线追踪、异机 CUDA 和跨组织独立复验。
