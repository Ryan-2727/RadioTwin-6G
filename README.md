# RadioTwin-6G

**Interactive 3D wireless propagation and OFDM sensing for intelligent transportation.**

RadioTwin-6G is a local research workstation for studying how radio site placement, road geometry and receiver processing affect communication coverage and monostatic OFDM sensing. It combines analytical models, NVIDIA Sionna RT and archived experiments in a browser interface.

![RadioTwin-6G v7.0 during a verified CUDA ray-tracing run, showing direct and reflected paths between TX and RX](docs/workstation-v7.0-ray-tracing.png)

[Quick start](#quick-start) · [Research results](#research-results) · [Reproduce](#reproduce-the-road-studies) · [Demo](docs/demo.md) · [CPU checks](https://github.com/Ryan-2727/RadioTwin-6G/actions/workflows/cpu-checks.yml) · [中文说明](#中文说明)

## Capabilities

| Workspace | Models and outputs |
| --- | --- |
| Free space | Link budget, propagation delay and 2D received-power map |
| Ray tracing | Direct and specular paths, complex CIR, sampled coverage and antenna selection (CUDA) |
| Traffic | Quasi-static vehicle trajectory with path, received-power and delay profiles (CUDA) |
| Experiments | Frequency and transmitter-height sweeps, configuration import, JSON and CSV export (CUDA) |
| ISAC | Range–Doppler estimation, CFAR detection, OFDM BER, road clutter and moving-target indication (MTI); optional RT coupling |
| Offline | Experiment replay, numerical consistency checks and 2D/3D mapped-corridor review without an API or CUDA |

The workstation is **v7.0.0**. Research experiments through **V10.3** run through separate Python command-line tools for mapped-road site comparisons, 2×2 MIMO beam selection (two-element linear arrays at each end), RT static clutter and time-domain high-mobility sensing. The browser also supports archived road-joint result inspection.

## Research results

| Experiment | Observed result | Evidence |
| --- | --- | --- |
| 3 GHz free-space baseline, 100 m, 30 dBm, isotropic antennas | 81.99 dB path loss, −51.99 dBm received power, 333.56 ns delay | [RT verification](docs/rt-v0.3-verification.json) |
| Building shadow in the procedural intersection | Between X = 18 and 24 m, power falls 12.22 dB and first arrival is delayed by 96.73 ns | [Traffic run](docs/traffic-v0.4-verification.json) |
| Fixed site-placement rule on OSM corridors | Bern coverage improves from 10/37 to 37/37 samples; Zürich coverage stays at 37/37 and sensing detections decrease from 66/74 to 63/74 | [Holdout and prospective evaluation](docs/research-v10-candidate.md) |
| 2×2 MIMO beam selection and clutter processing | Zürich site B coverage increases from 31/37 to 37/37. Moving-target range MAE changes from 2.673 to 0.108 m on the respective detected subsets (37/37 and 36/37) | [Clutter and beam benchmark](docs/research-v10.2-clutter-beam-joint.md) |
| High-mobility OFDM at 24 GHz | Simulated ICI power fraction rises from 0.058% at 10 m/s to 8.145% at 120 m/s; the fixed two-path model yields candidates within the secondary-path matching tolerance at 29/29 blocked samples on Martigny site B | [High-mobility benchmark](docs/research-v10.3-high-mobility-integration.md) |
| Sensitivity of the site rule | Across 20 sensing seeds, Bern passes the fixed improvement criteria in 20/20 runs, Oakland, Zürich and Martigny in 0/20. Four additional RT runs at default building heights of 6 m or 12 m preserve the original Bern/Martigny coverage and detection counts | [Sensitivity experiments](docs/research-methodology.md#统计与物理敏感性) |

These are analytical and simulation results under documented conditions. See [the research methodology](docs/research-methodology.md) and [results summary](docs/core-results.md) for controls, negative results, model limits and contributions. The [archived evidence](data/road-benchmarks/README.md) contains the corresponding complex channels, geometry and numerical outputs.

## Quick start

Requirements: Node.js 24, a WebGL 2 browser, and Python 3.11 for the API. On Windows use PowerShell from the repository root.

### Offline review

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [http://127.0.0.1:5173/?mode=offline](http://127.0.0.1:5173/?mode=offline) and choose **Open result JSON**. Try the [frequency sweep](docs/experiments/frequency.json) or [Bern corridor joint result](docs/research-v4.0-bern-joint.json). For the latter, optionally load the [corridor map](examples/research-v4.0/bern/map.json) to display the buildings and line-of-sight links. The map is checked against the recorded SHA-256 digest.

The [Bern 3D review screenshot](docs/workstation-v7.0-offline-osm-3d.png) shows the stored road experiment, site selection and drive-by SNR.

### CPU simulation

In a second terminal at the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open [the workstation](http://127.0.0.1:5173/) for free-space analysis, or [Joint OFDM](http://127.0.0.1:5173/?mode=isac&experiment=joint) for range–Doppler and BER experiments.

### CUDA ray tracing

Use a CUDA-capable NVIDIA GPU with the separate RT dependencies. The verified setup uses an RTX 4060 Laptop GPU with driver 610.88.

```powershell
python -m venv .venv-rt
.\.venv-rt\Scripts\python.exe -m pip install -r backend/requirements-rt.txt
.\.venv-rt\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Run this API in place of the CPU API. Choose **Ray tracing**, **Traffic** or **Experiments** in the workstation. Once dependencies are installed, Windows users can also start both services with `.\scripts\dev.ps1 -Mode cpu` or `.\scripts\dev.ps1 -Mode rt`. On POSIX shells, use `npm` and the virtual environment's `bin/python`.

Interactive examples and offline preview instructions are in the [demo guide](docs/demo.md).

## Architecture

```mermaid
flowchart LR
    Geo[Scene JSON / OSM geometry] --> RT[Sionna RT]
    Geo --> UI[React / Three.js]
    UI <--> API[FastAPI]
    API --> FS[Free-space model]
    API --> RT
    API --> OFDM[OFDM communication and sensing]
    RT --> OFDM
    API --> Data[Experiment JSON / CSV]
    Data --> Offline[Offline browser review]
```

The frontend uses Vite and Three.js. FastAPI exposes the numerical models, with NumPy-backed OFDM processing and optional Sionna RT. Shared scene positions follow the east–north–up convention in meters. API frequencies use Hz, transmit powers use dBm and absolute propagation delays use ns.

| Directory | Responsibility |
| --- | --- |
| [`frontend/`](frontend/) | Workstation, scene rendering and offline data inspection |
| [`backend/`](backend/) | API, propagation, OFDM models and numerical validation |
| [`shared/scenes/`](shared/scenes/) | Shared procedural scene geometry |
| [`tools/`](tools/) | Road experiments, batch execution, result checks and CSV interchange |
| [`examples/`](examples/) | Reproducible input configurations |
| [`data/`](data/road-benchmarks/) | Checksummed road benchmark inputs, outputs and reference calculations |
| [`docs/`](docs/) | Model descriptions, experimental reports and archived results |

Live API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). With either API running, reproduce the free-space baseline from the repository root:

```powershell
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/propagation `
  -ContentType application/json -InFile examples/free-space-100m.json).link
```

## Research and reproducibility

### Reproduce the road studies

Install the CPU requirements and run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m tools.reproduce_road_study artifacts/mapped-road-replay
```

The command verifies the archive, rebuilds the stored corridor geometry, checks site scores, replays the OFDM studies and records numerical and byte comparisons in `report.json`. It requires no GPU or external map query. [Data inventory and CUDA reproduction](data/road-benchmarks/README.md).

| Topic | Documentation |
| --- | --- |
| Propagation, ray tracing and controlled sweeps | [Experiment methodology](docs/experiments/README.md) · [RT baselines](docs/research-v1.1-rt-baseline.md) |
| OFDM range–Doppler, joint sensing and BER | [Single-target model](docs/isac-v2.0.md) · [Joint OFDM](docs/ofdm-v4.0.md) · [v7.0 processing](docs/isac-v7.0.md) |
| Road sensing and static clutter | [Road model](docs/road-sensing-v6.0.md) · [V10.2 clutter benchmark](docs/research-v10.2-clutter-beam-joint.md) |
| Cross-corridor evaluation and independent recalculation | [Three-case benchmark](docs/research-v3.1-benchmark.md) · [Trajectory sensitivity](docs/research-v3.2-trajectory-sensitivity.md) · [Site robustness](docs/research-v3.3-site-robustness.md) · [Research review](docs/research-review.md) |
| Array and mobility experiments | [V10.1 array benchmark](docs/research-v10.1-road-enhancements.md) · [V10.3 high-mobility model](docs/research-v10.3-high-mobility-integration.md) · [6G-ISAC-Lab](https://github.com/Ryan-2727/6G-ISAC-Lab) |
| Research context and citation | [Methodology and contribution](docs/research-methodology.md) · [References](docs/references.md) · [Cite this software](CITATION.cff) |

### Regression checks

From the repository root with CPU and frontend dependencies installed:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip install ruff==0.17.6
.\.venv\Scripts\python.exe -m ruff check --select E4,E7,E9,F backend tools
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
cd frontend
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The [CPU workflow](.github/workflows/cpu-checks.yml) also runs numerical verification and archived road-result replay on Ubuntu. For additional CUDA checks, run `backend.verify_rt`, `backend.verify_traffic` and `backend.verify_experiments` using the RT environment. The [RT constraints](backend/constraints-rt.txt) record transitive versions from the verified Windows Python 3.11 CUDA environment. See [the demo guide](docs/demo.md#cuda-regression) for the PowerShell commands.

## Model scope and limitations

Geometry and material parameters are idealized. The mapped scenes use OpenStreetMap building footprints and inferred heights where needed. The default RT configuration uses direct and single-reflection paths; the coverage map is a sampled estimate and vehicle traces are quasi-static. The OFDM models use idealized receiver synchronization, point targets and documented channel assumptions. The platform has local computational validation. Field calibration, independent off-machine CUDA reproduction and cross-organization acceptance remain open. The 6G designation describes the research direction.

## 中文说明

RadioTwin-6G 是面向智能交通场景的三维无线传播与 OFDM 通感仿真工作台，支持链路预算、射线追踪、道路轨迹、参数扫描、距离–多普勒估计及断网结果回读。研究部分以程序化场景和 OSM 道路几何对照站位、阵列波束、杂波抑制与高速移动效应。

- [快速演示和离线操作](docs/demo.md)
- [主要仿真结果及适用条件](docs/core-results.md)
- [研究问题、实验方法和敏感性分析](docs/research-methodology.md)
- [复现指南](docs/research-review.md) · [完整数据索引](data/road-benchmarks/README.md) · [参考文献](docs/references.md)
- [版本记录](CHANGELOG.md) · [验证状态](PROGRESS.md)

## License and attribution

Project code is licensed under [MIT](LICENSE). Development used AI assistance; [project contributions and attribution](docs/research-methodology.md#归属及贡献) describe the scope. Ray tracing uses NVIDIA Sionna RT; see [third-party notices](THIRD_PARTY_NOTICES.md). Mapped road geometry uses © OpenStreetMap contributors under the [ODbL 1.0](https://www.openstreetmap.org/copyright).
