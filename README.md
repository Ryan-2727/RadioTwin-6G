# RadioTwin-6G

**Interactive 3D Wireless Propagation and OFDM Sensing Workstation**

![RadioTwin-6G 1.0 showing the 3D street scene and a live CUDA frequency sweep](docs/workstation-v1.0.png)

RadioTwin-6G 7.0 combines a 3D propagation workbench with CPU OFDM experiments and optional CUDA RT coupling. Compare processing and receiver choices on one OFDM frame, or replay a modeled road and compare four matched-noise sensing conditions.

[Propagation demo](docs/radiotwin-v1.0-demo.mp4) · [v7.0 models and numerical results](docs/isac-v7.0.md) · [Version history](CHANGELOG.md)

## Quick start

Install Node.js 24 and use a browser with WebGL 2 for the 3D scene. From the repository root, start Vite:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

**Offline review** needs only Vite. Open [the offline workspace](http://127.0.0.1:5173/?mode=offline) and choose **Open result JSON**. Load the repository's [frequency sweep](docs/experiments/frequency.json) or [height sweep](docs/experiments/height.json). Each file contains a recorded CUDA run. The review checks the file format and numerical consistency in the browser.

**Free-space calculation and OFDM sensing** use Python 3.11. In another terminal at the repository root, start the API using the CPU requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

**Ray tracing, traffic and live experiments** use the separate RT requirements. The tested Windows setup uses a CUDA-capable NVIDIA GPU (RTX 4060 Laptop GPU, driver 610.88). Start this API in place of the CPU API:

```powershell
python -m venv .venv-rt
.\.venv-rt\Scripts\python.exe -m pip install -r backend/requirements-rt.txt
.\.venv-rt\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open [the scene workspace](http://127.0.0.1:5173/) for live calculations. On POSIX shells, use the virtual environment's `bin/python` and `npm` instead of `npm.cmd`.

After installing dependencies on Windows, run `.\scripts\dev.ps1 -Mode cpu` or `.\scripts\dev.ps1 -Mode rt` to start both services from the repository root. The header reports the active backend capability.

- Left-drag to orbit, scroll to zoom, or right-drag to pan.
- Use the viewport buttons for a top view, a perspective view, the ground grid, or camera framing.
- Select TX-01 or RX-01 in the object list or directly in the viewport. Edit X, Y and Z, then choose **Apply position** or press Enter.
- Set the transmitter frequency in GHz and power in dBm. **Free space** recalculates automatically.
- Choose **Ray tracing**, select the TX antenna and click **Trace paths**. The solver traces direct and single-reflection paths with an isotropic RX. Run a new trace after applying a position or radio setting. **Download JSON** saves the inputs, path vertices, CIR, coverage and solver metadata.
- Choose **Traffic** → **Trace route**, then **Play route** or move the sample slider. The vehicle position, paths, profiles and sample table stay in sync. Apply a different TX position or radio setting and trace the route again to calculate a new set of samples.
- Choose **Experiments**, select carrier frequency or TX height, and run a sweep with 2–12 points. The TX and RX positions and radio settings come from the stationary scene. Set the TX pattern in **Ray tracing**. Use **Cancel scan** to stop scheduling further points. Save or load the configuration and export a completed run as JSON and CSV.
- Choose **Offline** or start at `/?mode=offline` and open a result JSON. The workbench shows the original run metadata and marks it as **Precomputed**. Open a committed [frequency sweep](docs/experiments/frequency.json), [height sweep](docs/experiments/height.json), or [Bern mapped road joint result](docs/research-v4.0-bern-joint.json) (optionally overlaying [Bern corridor map JSON](examples/research-v4.0/bern/map.json) verified locally by SHA-256) to inspect the ENU corridor view, building footprints, site LoS/blockage links and route SNR chart without the solver.
- Choose [**ISAC**](http://127.0.0.1:5173/?mode=isac), enter target range and radial velocity, and choose **Run OFDM simulation**. The spectrum shows the peak relative to the other search bins. The results table reports the input, peak estimate, signed error and FFT bin spacing. **Export OFDM JSON** saves the spectrum and run settings.
- In ISAC choose **Joint OFDM** to configure up to four targets, the CFAR algorithm and its nominal false-alarm probability. **Signal processing** exposes tapering, modulation, receiver processing and sub-bin fitting. With CUDA RT, the communication channel can use the CIR of the current scene link. Hover over the spectrum or use its arrow keys to inspect bins, adjust the color floor and export a labeled PNG. [Open Joint OFDM](http://127.0.0.1:5173/?mode=isac&experiment=joint)
- In ISAC choose **Road sensing** to replay all 23 samples in the 3D scene, inspect blockage and zero-Doppler bins, and compare four spectra at a selected sample. Choose analytic scatterers or CUDA RT static paths as the clutter source. [Open Road sensing](http://127.0.0.1:5173/?mode=isac&experiment=road)
- **Reset scene** restores the initial transmitter, receiver, radio settings, selection, grid, and camera.

On touch screens drag with one finger to orbit, pinch with two fingers to zoom, and move both fingers together to pan. On the focused canvas, arrow keys pan and `+` / `-` zoom. Camera presets and reset are available as keyboard-focusable buttons.

## Architecture

```mermaid
flowchart LR
    Scene[Shared JSON geometry] --> View[React and Three.js scene]
    Scene --> RT[Sionna RT path and coverage solvers]
    View --> API[FastAPI on loopback]
    API --> FS[Free-space model]
    API --> RT
    FS --> Results[Link and coverage results]
    RT --> Results
    Results --> View
    Results --> Export[Experiment JSON and CSV]
    Export --> Offline[Browser-only JSON review]
    Sensing[OFDM sensing workspace] --> API
    API --> OFDM[CPU monostatic OFDM model]
    OFDM --> Sensing
```

Vite serves the browser application and proxies local API calls. Traffic and experiments call the same ray tracer as the static scene, with controlled changes to input positions or radio parameters. RX and TX positions use meters along east, north and up. API frequencies use Hz, powers use dBm and absolute arrival delays use ns.

## Propagation models

The free-space solver uses Euclidean distance, path loss `20 log10(4πdf/c)` and one-way delay `d/c`. Both antennas have 0 dBi gain. At 3 GHz, 100 m and 30 dBm TX power, the result is 81.99 dB path loss, 333.56 ns delay and −51.99 dBm received power.

Ray tracing uses the same building bodies as the viewport and an idealized concrete ground slab. The concrete model is valid for the selected 1–100 GHz band. The solver requires TX and RX above ground, outside building bodies and at least 1 m apart. Geometry, material thickness and antenna patterns are idealized. The active mechanisms are line of sight and one specular bounce.

Both maps use 48 × 48 cells at 3 m spacing, follow the RX height, and share a fixed −90 to −30 dBm scale. In ray tracing, the map reports Monte Carlo cell-average RSS for an ideal isotropic receiver. Its blank cells have no detected contribution or are within 1 m of TX. The ray tracer skips a coplanar map when TX and RX have the same height. The path table reports each complex coefficient and its power gain separately. The displayed link power sums linear path powers without phase interference. [Sionna RT path API](https://nvlabs.github.io/sionna/rt/api/paths.html) · [Radio map solver](https://nvlabs.github.io/sionna/rt/api/radio_map_solvers.html)

Traffic mode computes 23 quasi-static snapshots along 132 m at 6 m spacing and a nominal speed of 10 m/s. It reports noncoherent path power and the earliest modeled arrival at each position. In the default configuration, a building blocks the direct path between X = 18 m and X = 24 m. Power falls by 12.22 dB and the first arrival is 96.73 ns later. [Traffic reference run](docs/traffic-v0.4-verification.json)

Link experiments compute direct and single-reflection paths at each sampled frequency or height. The frequency sweep keeps the geometry fixed. The height sweep changes the link geometry at a fixed frequency. Each result JSON includes the actual configuration and path data. [Reference comparisons and limitations](docs/experiments/README.md)

The local API documents `POST /api/propagation`, `POST /api/ray-tracing`, `POST /api/traffic/trace` and `POST /api/experiments/link` at **http://127.0.0.1:8000/docs**. Coordinates are in meters, frequency in Hz, and transmit power in dBm.

## OFDM sensing

The `POST /api/isac/ofdm` endpoint uses known OFDM data symbols to estimate range and radial velocity from a normalized point-target echo. The carrier is 24 GHz and positive velocity means approaching. The default input of 80 m and −12 m/s estimates 78.07 m and −11.71 m/s on the original FFT grid. [Example request](examples/ofdm-single-target.json) · [Model, limitations and two-factor experiment](docs/isac-v2.0.md)

The `POST /api/isac/ofdm/joint` endpoint processes the same BPSK grid in a monostatic CA-CFAR receiver and a time-domain OFDM AWGN link. It returns detections, bit counts and simulated and theoretical BER. [Joint request](examples/ofdm-joint.json) · [Algorithms and simulation statistics](docs/ofdm-v4.0.md)

The `POST /api/isac/ofdm/road` endpoint combines the procedural urban geometry with the sampled vehicle trajectory. It reports direct visibility and compares clean, static-clutter and zero-Doppler-suppressed spectra using the same receiver noise. [Road request](examples/ofdm-road.json) · [Geometry, clutter and verification](docs/road-sensing-v6.0.md)

## Reproduce the examples

The [long-term research review guide](docs/research-review.md) includes a versioned West Oakland map, measured computational timings, CUDA reference runs and the independent recalculation commands for the development-route comparison.

The [two-case research experiment](docs/research-v3.0-two-case.md) runs West Oakland and the procedural intersection through the same CLI. It supports fresh CUDA tracing, CPU replay from the archived CIR and offline inspection of both exports.

The [fixed three-case benchmark](docs/research-v3.1-benchmark.md) adds an analytic reference and reproducible plots. The [trajectory sensitivity experiment](docs/research-v3.2-trajectory-sensitivity.md) and [fixed-site comparison](docs/research-v3.3-site-robustness.md) record the tested conditions and per-case results.

The [local V10.0 research candidate](docs/research-v10-candidate.md) records geographic holdout results, a frozen prospective decision, CSV interchange and the local rollback rehearsal. The guide lists the evidence still needed for independent acceptance.

The [V10.1 road enhancements](docs/research-v10.1-road-enhancements.md) and [V10.2 clutter & beam joint benchmark](docs/research-v10.2-clutter-beam-joint.md) add optional v7.0 sensing processing (`hann` + `os` CFAR + parabolic interpolation) to `backend.verify_road_joint`, a 2×2 planar-array codebook benchmark (`backend.verify_road_arrays`), a 24 GHz RT monostatic clutter / MTI / beam joint evaluator (`backend.verify_road_clutter_beam`), a resumable multi-corridor batch runner (`tools/run_road_batch.py`), and an offline ENU 2D/3D OSM corridor + extruded building height view:

![RadioTwin-6G Offline road review showing Bern Marktgasse 3D extruded OSM buildings, stations A/B, LoS/blockage sightlines and route SNR](docs/workstation-v7.0-offline-osm-3d.png)

This command sends the [100 m baseline](examples/free-space-100m.json) from the repository root to the running CPU or CUDA API.

```powershell
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/propagation `
  -ContentType application/json -InFile examples/free-space-100m.json).link
```

With the CUDA API, open **Experiments** and choose **Load configuration**. Select the [frequency-sweep configuration](examples/frequency-sweep-config.json) and click **Run scan**. Compare the results with the [archived CUDA run](docs/experiments/frequency.json). See the [experiment notes](docs/experiments/README.md) for the assumed controls and numerical tolerances.

## Verification

For the CPU checks, use the CPU API environment. From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check --select E4,E7,E9,F backend tools
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv\Scripts\python.exe -m backend.verify_isac
.\.venv\Scripts\python.exe -m backend.verify_joint
.\.venv\Scripts\python.exe -m backend.verify_road_sensing
.\.venv\Scripts\python.exe -m backend.verify_isac_v7
cd frontend
npm.cmd audit
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

GitHub Actions runs the CPU model and browser suite, including offline review, on Ubuntu. The browser suite starts its own loopback API and serves the production build through Vite Preview. See the [workflow](.github/workflows/cpu-checks.yml).

For full CUDA verification, start again from the repository root:

```powershell
.\.venv-rt\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv-rt\Scripts\python.exe -m backend.verify_rt
.\.venv-rt\Scripts\python.exe -m backend.verify_traffic
.\.venv-rt\Scripts\python.exe -m backend.verify_experiments
$env:RADIO_PYTHON = (Resolve-Path .venv-rt/Scripts/python.exe).Path
$env:RADIO_TEST_RT = '1'
cd frontend
npm.cmd run build
npm.cmd test
```

If Playwright Chromium is missing, run `npx.cmd playwright install chromium` in `frontend`. To use installed Chrome on Windows, set `$env:RADIO_BROWSER_CHANNEL = 'chrome'` before the tests.

## Demo and limitations

The [three-minute walkthrough](docs/demo.md) covers the free-space baseline, the building-shadow transition and the offline replay. It includes a laptop-only fallback using the recorded CUDA outputs.

The city and materials are procedural and uncalibrated. The RT solver uses idealized antennas, direct propagation and a single specular bounce. Grid coverage is a sampled estimate, and trajectory results are quasi-static snapshots. The joint OFDM experiment assumes independent receiver noise, perfect synchronization, an ideal point-target scene and a unity-gain AWGN link. The archived statistics describe those simulation conditions.

## 中文说明

**面向智能交通的交互式三维无线传播和 OFDM 通感工作台（软件 v7.0 + 研究 V10.2）。** 工作台支持自由空间解析、CUDA 射线追踪、轨迹回放、参数扫描、断网离线复核（含 2D ENU / 3D OSM 走廊视口、本地 SHA-256 校验的地图和双站 SNR 曲线）以及 **ISAC**（单目标、联合 OFDM、道路杂波对照、Hann/OS-CFAR/插值与 RT 耦合）。命令行额外提供多走廊断点续跑 `tools/run_road_batch.py`、冻结 OSM 道路 2×2 阵列码本对照 `backend.verify_road_arrays` 和 24 GHz 静态杂波联合基准 `backend.verify_road_clutter_beam`。

射线追踪采用程序化或导入的理想化混凝土几何，材料和天线未经实测校准。轨迹回放展示离散准静态快照。详见 [路线图](plan.md)、[V10.1 道路增强记录](docs/research-v10.1-road-enhancements.md)、[V10.2 杂波与波束联合基准](docs/research-v10.2-clutter-beam-joint.md) 和 [进度记录](PROGRESS.md)。

## License and attribution

Project code is licensed under [MIT](LICENSE). The project was developed with Codex assistance and uses NVIDIA Sionna RT for ray tracing. See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream software and attribution.
