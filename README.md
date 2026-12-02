# RadioTwin-6G

**Interactive 3D Wireless Propagation Workstation**

![RadioTwin-6G 1.0 showing the 3D street scene and a live CUDA frequency sweep](docs/workstation-v1.0.png)

How do carrier frequency, base-station height, and building obstruction change a wireless link? RadioTwin-6G 1.0 lets you vary one factor at a time in a procedural urban intersection. Compare free-space predictions with Sionna RT, follow a vehicle along a sampled route, or review a saved experiment offline. ISAC integration awaits independent algorithm validation.

[Recorded demo](docs/radiotwin-v1.0-demo.mp4) · [Core results](docs/core-results.md) · [Version history](CHANGELOG.md)

## Quick start

Install Node.js 24 and use a browser with WebGL 2 for the 3D scene. From the repository root, start Vite:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

**Offline review** needs only Vite. Open [the offline workspace](http://127.0.0.1:5173/?mode=offline) and choose **Open result JSON**. Load the repository's [frequency sweep](docs/experiments/frequency.json) or [height sweep](docs/experiments/height.json). Each file contains a recorded CUDA run. The review checks the file format and numerical consistency in the browser.

**Free-space calculation** uses Python 3.11. In another terminal at the repository root, start the API using the CPU requirements:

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

- Left-drag to orbit, scroll to zoom, or right-drag to pan.
- Use the viewport buttons for a top view, a perspective view, the ground grid, or camera framing.
- Select TX-01 or RX-01 in the object list or directly in the viewport. Edit X, Y and Z, then choose **Apply position** or press Enter.
- Set the transmitter frequency in GHz and power in dBm. **Free space** recalculates automatically.
- Choose **Ray tracing**, select the TX antenna and click **Trace paths**. The solver traces direct and single-reflection paths with an isotropic RX. Run a new trace after applying a position or radio setting. **Download JSON** saves the inputs, path vertices, CIR, coverage and solver metadata.
- Choose **Traffic** → **Trace route**, then **Play route** or move the sample slider. The vehicle position, paths, profiles and sample table stay in sync. Apply a different TX position or radio setting and trace the route again to calculate a new set of samples.
- Choose **Experiments**, select carrier frequency or TX height, and run a sweep with 2–12 points. The TX and RX positions and radio settings come from the stationary scene. Set the TX pattern in **Ray tracing**. Use **Save configuration** and **Load configuration** to rerun the setup, or export the completed run as JSON and CSV.
- Choose **Offline** or start at `/?mode=offline` and open a result JSON. The workbench shows the original run metadata and marks it as **Precomputed**. Open a committed [frequency sweep](docs/experiments/frequency.json) or [height sweep](docs/experiments/height.json) to try it without the solver.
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
```

Vite serves the browser application and proxies local API calls. Traffic and experiments call the same ray tracer as the static scene, with controlled changes to input positions or radio parameters. RX and TX positions use meters along east, north and up. API frequencies use Hz, powers use dBm and absolute arrival delays use ns.

## Propagation models

The free-space solver uses Euclidean distance, path loss `20 log10(4πdf/c)` and one-way delay `d/c`. Both antennas have 0 dBi gain. At 3 GHz, 100 m and 30 dBm TX power, the result is 81.99 dB path loss, 333.56 ns delay and −51.99 dBm received power.

Ray tracing uses the same building bodies as the viewport and an idealized concrete ground slab. The concrete model is valid for the selected 1–100 GHz band. The solver requires TX and RX above ground, outside building bodies and at least 1 m apart. Geometry, material thickness and antenna patterns are idealized. The active mechanisms are line of sight and one specular bounce.

Both maps use 48 × 48 cells at 3 m spacing, follow the RX height, and share a fixed −90 to −30 dBm scale. In ray tracing, the map reports Monte Carlo cell-average RSS for an ideal isotropic receiver. Its blank cells have no detected contribution or are within 1 m of TX. The ray tracer skips a coplanar map when TX and RX have the same height. The path table reports each complex coefficient and its power gain separately. The displayed link power sums linear path powers without phase interference. [Sionna RT path API](https://nvlabs.github.io/sionna/rt/api/paths.html) · [Radio map solver](https://nvlabs.github.io/sionna/rt/api/radio_map_solvers.html)

Traffic mode computes 23 quasi-static snapshots along 132 m at 6 m spacing and a nominal speed of 10 m/s. It reports noncoherent path power and the earliest modeled arrival at each position. In the default configuration, a building blocks the direct path between X = 18 m and X = 24 m. Power falls by 12.22 dB and the first arrival is 96.73 ns later. [Traffic reference run](docs/traffic-v0.4-verification.json)

Link experiments compute direct and single-reflection paths at each sampled frequency or height. The frequency sweep keeps the geometry fixed. The height sweep changes the link geometry at a fixed frequency. Each result JSON includes the actual configuration and path data. [Reference comparisons and limitations](docs/experiments/README.md)

The local API documents `POST /api/propagation`, `POST /api/ray-tracing`, `POST /api/traffic/trace` and `POST /api/experiments/link` at **http://127.0.0.1:8000/docs**. Coordinates are in meters, frequency in Hz, and transmit power in dBm.

## Reproduce the examples

This command sends the [100 m baseline](examples/free-space-100m.json) from the repository root to the running CPU or CUDA API.

```powershell
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/propagation `
  -ContentType application/json -InFile examples/free-space-100m.json).link
```

With the CUDA API, open **Experiments** and choose **Load configuration**. Select the [frequency-sweep configuration](examples/frequency-sweep-config.json) and click **Run scan**. Compare the results with the [archived CUDA run](docs/experiments/frequency.json). See the [experiment notes](docs/experiments/README.md) for the assumed controls and numerical tolerances.

## Verification

For the CPU checks, use the environment from **Free-space calculation**. From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
cd frontend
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

The city and materials are procedural and uncalibrated. The RT solver uses idealized antennas, direct propagation and a single specular bounce. It omits diffraction, transmission through buildings and diffuse scattering. Grid coverage is a sampled estimate, and trajectory results are quasi-static snapshots. Received path powers are summed without phase interference. Field measurements, continuous time-varying channels and ISAC processing are outside this release scope.

## 中文说明

**面向智能交通的交互式三维无线传播工作台。** V1.0 提供自由空间解析计算、Sionna RT、车辆轨迹、参数对照实验和离线复核。使用 X 东、Y 北、Z 向上的米制坐标。没有 CUDA 时仍可运行自由空间模式，或使用纯前端 **Offline** 回读已保存的实验结果。ISAC 集成等待独立算法验收。

射线追踪采用程序化混凝土场景，材料和几何未经实测校准。轨迹回放展示离散位置的传播结果，速度用于换算采样时间。详见 [路线图](plan.md) 和 [进度记录](PROGRESS.md)。

## License and attribution

Project code is licensed under [MIT](LICENSE). The project was developed with Codex assistance and uses NVIDIA Sionna RT for ray tracing. See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream software and attribution.
