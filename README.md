# RadioTwin-6G

**Interactive 3D Wireless Propagation and ISAC Research Platform**

![RadioTwin-6G v0.4 with an eastbound vehicle, a reflected path and trajectory profiles](docs/workstation-v0.4.png)

RadioTwin-6G is a browser workstation for exploring wireless propagation. It uses Sionna RT to sample an eastbound vehicle link in a procedural urban intersection and to compare controlled frequency and transmitter-height scans. The static ray-tracing and free-space modes provide link, CIR and coverage analysis.

## Quick start

Install Python 3.11, Node.js 24 LTS (or a supported version in [package.json](frontend/package.json)), and a browser with WebGL 2.

For ray tracing, a CUDA-capable NVIDIA GPU and current compatible driver are required for the tested Windows setup. Start the API from the repository root:

```powershell
python -m venv .venv-rt
.\.venv-rt\Scripts\python.exe -m pip install -r backend/requirements-rt.txt
.\.venv-rt\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

In a second terminal at the repository root, start the frontend:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open **http://127.0.0.1:5173**. For the free-space mode on its own, use `.venv` and `backend/requirements.txt` in the API commands. On POSIX shells, use the virtual environment's `bin/python` and `npm`. The V0.3 RT verification environment is Windows with NVIDIA CUDA.

- Left-drag to orbit, scroll to zoom, or right-drag to pan.
- Use the viewport buttons for a top view, a perspective view, the ground grid, or camera framing.
- Select TX-01 or RX-01 in the object list or directly in the viewport. Edit X, Y and Z, then choose **Apply position** or press Enter.
- Set the transmitter frequency in GHz and power in dBm. **Free space** recalculates automatically.
- Choose **Ray tracing**, select the TX antenna and click **Trace paths**. V0.3 traces direct and single-reflection paths with an isotropic RX. Run a new trace after applying a position or radio setting. **Download JSON** saves the inputs, path vertices, CIR, coverage and solver metadata.
- Choose **Traffic** → **Trace route**, then **Play route** or move the sample slider. The vehicle position, paths, profiles and sample table stay in sync. Apply a different TX position or radio setting and trace the route again to calculate a new set of samples.
- Choose **Experiments**, select carrier frequency or TX height, and run a sweep with 2–12 points. The TX and RX positions and radio settings come from the stationary scene. Set the TX pattern in **Ray tracing**. Use **Save configuration** and **Load configuration** to rerun the setup, or export the completed run as JSON and CSV.
- Choose **Offline** or start at `/?mode=offline` and open a result JSON. The workbench shows the original run metadata and marks it as **Precomputed**. Open a committed [frequency sweep](docs/experiments/frequency.json) or [height sweep](docs/experiments/height.json) to try it without the solver.
- **Reset scene** restores the initial transmitter, receiver, radio settings, selection, grid, and camera.

On touch screens drag with one finger to orbit, pinch with two fingers to zoom, and move both fingers together to pan. On the focused canvas, arrow keys pan and `+` / `-` zoom. Camera presets and reset are available as keyboard-focusable buttons.

## Propagation models

The free-space solver uses Euclidean distance, path loss `20 log10(4πdf/c)` and one-way delay `d/c`. Both antennas have 0 dBi gain. At 3 GHz, 100 m and 30 dBm TX power, the result is 81.99 dB path loss, 333.56 ns delay and −51.99 dBm received power.

Ray tracing uses the same building bodies as the viewport and an idealized concrete ground slab. The concrete model is valid for the selected 1–100 GHz band. The solver requires TX and RX above ground, outside building bodies and at least 1 m apart. Geometry, material thickness and antenna patterns are idealized. The active mechanisms are line of sight and one specular bounce.

Both maps use 48 × 48 cells at 3 m spacing, follow the RX height, and share a fixed −90 to −30 dBm scale. In ray tracing, the map reports Monte Carlo cell-average RSS for an ideal isotropic receiver. Its blank cells have no detected contribution or are within 1 m of TX. The ray tracer skips a coplanar map when TX and RX have the same height. The path table reports each complex coefficient and its power gain separately. The displayed link power sums linear path powers without phase interference. [Sionna RT path API](https://nvlabs.github.io/sionna/rt/api/paths.html) · [Radio map solver](https://nvlabs.github.io/sionna/rt/api/radio_map_solvers.html)

Traffic mode computes 23 quasi-static snapshots along 132 m at 6 m spacing and a nominal speed of 10 m/s. It reports noncoherent path power and the earliest modeled arrival at each position. In the default configuration, a building blocks the direct path between X = 18 m and X = 24 m. Power falls by 12.22 dB and the first arrival is 96.73 ns later. [Traffic reference run](docs/traffic-v0.4-verification.json)

Link experiments compute direct and single-reflection paths at each sampled frequency or height. The frequency sweep keeps the geometry fixed. The height sweep changes the link geometry at a fixed frequency. Each result JSON includes the actual configuration and path data. [Reference comparisons and limitations](docs/experiments/README.md)

The local API documents `POST /api/propagation`, `POST /api/ray-tracing`, `POST /api/traffic/trace` and `POST /api/experiments/link` at **http://127.0.0.1:8000/docs**. Coordinates are in meters, frequency in Hz, and transmit power in dBm.

## Verification

From the repository root:

```powershell
.\.venv-rt\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv-rt\Scripts\python.exe -m backend.verify_rt
.\.venv-rt\Scripts\python.exe -m backend.verify_traffic
.\.venv-rt\Scripts\python.exe -m backend.verify_experiments
$env:RADIO_PYTHON = (Resolve-Path .venv-rt/Scripts/python.exe).Path
$env:RADIO_TEST_RT = '1'
cd frontend
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The browser tests run their own loopback API and serve the production build through Vite Preview. Without the RT environment variables they run the free-space cases using `.venv`. To use installed Chrome on Windows, set `$env:RADIO_BROWSER_CHANNEL = 'chrome'` before running the tests.

## 中文说明

**面向智能交通与通感一体化的交互式三维无线传播仿真平台。** V0.4 使用 X 东、Y 北、Z 向上的米制坐标。选择 **Traffic** 可沿固定车道计算并回放 23 个快照，联动查看三维路径、功率、首达时延和逐点数据。自由空间和静态射线追踪模式仍可用于链路对照。

射线追踪采用程序化混凝土场景，材料和几何未经实测校准。轨迹回放展示离散位置的传播结果，速度用于换算采样时间。详见 [路线图](plan.md) 和 [进度记录](PROGRESS.md)。

## Dependencies

The browser application uses React and Three.js (MIT) and Lucide icons (ISC, with MIT-licensed Feather portions). The backend uses FastAPI and Pydantic (MIT), Uvicorn (BSD-3-Clause), Sionna RT (Apache-2.0), Mitsuba (BSD-3-Clause) and Dr.Jit (BSD-3-Clause). The development tools include Vite (MIT), TypeScript and Playwright (Apache-2.0). Project licensing will be decided before the public release.
