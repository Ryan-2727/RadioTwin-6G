# 研究 V10.2 · 真实 OSM 走廊 2×2 阵列波束与 24 GHz RT 静态杂波 / MTI 联合基准

2026-12-20 在 Windows 11（Build 22631）、Python 3.11.8、NumPy 2.4.6、RTX 4060 Laptop GPU（驱动 610.88，Sionna RT 2.2.1 / Mitsuba 3.9.1 / Dr.Jit 1.5.0，后端 `cuda_ad_mono_polarized`）上运行仿真实验。所有历史 V2.0–V10.1 默认接口和归档哈希保持不变。

## 模型与控制变量

- **场景与通信阵列**：复用 V10.1 冻结的 Zürich Limmatquai 与 Martigny Rue de la Poste OSM 走廊几何（37 采样点、3 m 步长、10 m/s）及 [verify_road_arrays.py](../backend/verify_road_arrays.py) 的 3 GHz 2×2 合成阵列复信道（固定 0° 宽边 vs `{-45, -20, 0, 20, 45}°` 码本选优，噪声约 −93.965 dBm，覆盖门限 SNR ≥ 5 dB）。
- **24 GHz 同址 RT 静态杂波**：新增 `backend.mapped_corridor.trace_corridor_clutter`，在同一冻结 OSM 建筑三角网格上以 `tx = rx = station`、`los = False` 追踪 24 GHz 同址一次镜面反射静态回波，沿用 v7.0 `amplitude_scale = 10^(-gain_db / 20)` 归一化至单位参考车回波功率（默认 `clutter_boost_db = 0.0`），注入频域基带响应 $H_{\rm clutter}[k] = s \sum_i a_i e^{-j2\pi k \Delta f \tau_i}$。
- **四条件同种子对照**（`seed = 20261203`，256 符号 × 128 子载波，120 kHz 间隔，名义 $P_{\rm fa}=0.001$）：
  1. `clean_rect_ca`：固定 0° 通信 + 无杂波 `rect + CA-CFAR`；
  2. `rt_clutter_rect_ca`：固定 0° 通信 + 24 GHz RT 静态杂波 + `rect + CA-CFAR`；
  3. `rt_clutter_mti_ca`：固定 0° 通信 + 24 GHz RT 静态杂波 + 复域慢时间去均值 MTI（`subtract_dc=True`）+ 零多普勒遮蔽 `CA-CFAR`；
  4. `beam_codebook_mti_hann_os`：2×2 五码字通信选优 + 24 GHz RT 静态杂波 + 复域 MTI + 周期 `Hann` 窗 + `OS-CFAR` + 抛物线子栅格插值。

## 24 GHz 同址 RT 静态杂波仿真统计

| 走廊与站位 | 24 GHz 静态反射径数 | 非相干回波增益（dB） | 归一化幅度系数 `amplitude_scale` |
| --- | ---: | ---: | ---: |
| Zürich A（站 0） | 2 | −63.680 | `1.528e+03` |
| Zürich B（站 1） | 2 | −89.460 | `2.972e+04` |
| Martigny A（站 0） | 4 | −89.251 | `2.901e+04` |
| Martigny B（站 1） | 4 | −70.557 | `3.372e+03` |

## 四条件仿真对比（运动车辆与停放目标）

> **科学口径说明**：1）复域 MTI 在消除零多普勒静态建筑杂波的同时，也会抑制径向速度为 0 m/s 的静止停放目标及近零多普勒盲区车辆，因此下表将运动车辆（`veh`）与停放目标（`park`）严格拆分报告；2）距离与速度 MAE 仅在各自条件的**命中样本子集**上计算（如 Zürich B 的 `2.673 → 0.108 m` 对应命中数从 `37/37` 变为 `36/37`，Martigny B 的 `2.975 → 0.093 m` 对应 `8/8` 变为 `7/8`）；3）本机 CUDA 原始归档位于 Git 忽略的 `artifacts/research-v10.2/`，干净仓库检出可通过 `backend/tests/test_road_clutter_beam.py` 在 CPU CI 验证回放与校验逻辑，或用下方命令在 CUDA 环境重新生成。

| 走廊及站位 | 条件 | 通信覆盖 | 运动车命中（命中/可见/总数） | 车距 MAE（m） | 车速 MAE（m/s） | 停放目标命中 | 零多普勒功率占比 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zürich A | `clean_rect_ca` | 37/37 | 37/37/37 | 2.597 | 0.456 | 29/37 | 0.103211 |
| Zürich A | `rt_clutter_rect_ca` | 37/37 | 37/37/37 | 2.597 | 0.456 | 29/37 | 0.313703 |
| Zürich A | `rt_clutter_mti_ca` | 37/37 | 37/37/37 | 2.597 | 0.494 | 0/37 | 0.000000 |
| Zürich A | `beam_codebook_mti_hann_os` | 37/37 | 37/37/37 | 0.113 | 0.101 | 1/37 | 0.012292 |
| Zürich B | `clean_rect_ca` | 31/37 | 37/37/37 | 2.673 | 0.379 | 26/37 | 0.409774 |
| Zürich B | `rt_clutter_rect_ca` | 31/37 | 37/37/37 | 2.673 | 0.379 | 28/37 | 0.477504 |
| Zürich B | `rt_clutter_mti_ca` | 31/37 | 36/37/37 | 2.667 | 0.389 | 0/37 | 0.000000 |
| Zürich B | `beam_codebook_mti_hann_os` | **37/37** | 36/37/37 | **0.108** | **0.026** | 8/37 | 0.011758 |
| Martigny A | `clean_rect_ca` | 37/37 | 37/37/37 | 2.614 | 0.481 | 29/37 | 0.105518 |
| Martigny A | `rt_clutter_rect_ca` | 37/37 | 37/37/37 | 2.614 | 0.481 | 29/37 | 0.300894 |
| Martigny A | `rt_clutter_mti_ca` | 37/37 | 37/37/37 | 2.614 | 0.519 | 0/37 | 0.000000 |
| Martigny A | `beam_codebook_mti_hann_os` | 37/37 | 37/37/37 | **0.116** | **0.105** | 1/37 | 0.013293 |
| Martigny B | `clean_rect_ca` | 25/37 | 8/8/37 | 2.975 | 0.535 | 31/37 | 0.633979 |
| Martigny B | `rt_clutter_rect_ca` | 25/37 | 8/8/37 | 2.975 | 0.535 | 31/37 | 0.661184 |
| Martigny B | `rt_clutter_mti_ca` | 25/37 | 8/8/37 | 2.975 | 0.820 | 0/37 | 0.000000 |
| Martigny B | `beam_codebook_mti_hann_os` | **28/37** | 7/8/37 | **0.093** | **0.033** | 2/37 | 0.006567 |

## 复算、局限与观察

- **CPU 回放逐字节一致**：保存 24 GHz 杂波 JSON 后在纯 CPU 环境（`.venv`）复跑，`zurich-west-clutter-beam.json`（`151DF148...`）与 `martigny-clutter-beam.json`（`6C80AC69...`）均与 CUDA 实跑逐字节一致。
- **零多普勒残留**：矩形窗 MTI 的零多普勒功率占比在表中舍入为 `0.000000`。慢时间去均值后施加周期 Hann 窗时，邻近多普勒的运动目标回波与噪声均可泄漏到零多普勒格。表中四个站位在 `beam_codebook_mti_hann_os` 条件下的占比约为 `0.66%–1.33%`，统计来自包含目标、杂波和噪声的完整仿真输出。各来源的贡献未单独测量。此外，该条件的 `OS-CFAR` 未屏蔽零多普勒行（`excluded_row=None`），且目标匹配允许 ±1 距离/速度栅格容差（`max(|Δr/Δr_bin|, |Δv/Δv_bin|) <= 1`），因此邻近多普勒泄漏或残留峰在停放目标附近仍可能产生少量匹配（如 Zürich B 的 `8/37`）。
- **物理局限**：波束码本改善了 Zürich B（`31/37 → 37/37`）和 Martigny B（`25/37 → 28/37`）的通信覆盖。Martigny B 的 29 个建筑遮挡点依然没有直达感知回波。模型使用理想化混凝土几何和单站点目标解析回波，未做现场实测校准。

```powershell
$out = 'artifacts/research-v10.2'
foreach ($road in 'zurich-west','martigny') {
    .\.venv-rt\Scripts\python.exe -m backend.verify_road_clutter_beam `
        --config "examples/research-v4.0/$road/joint.json" `
        --clutter-output "$out/$road-clutter-24g.json" `
        --arrays-baseline "artifacts/research-v10.1/$road-arrays-baseline.json" `
        --arrays-comparison "artifacts/research-v10.1/$road-arrays-comparison.json" `
        --output "$out/$road-clutter-beam.json"
}
```
