# RadioTwin-6G

**Interactive 3D Wireless Propagation and ISAC Research Platform**

![RadioTwin-6G V0.8 showing the 3D street scene and a live CUDA frequency sweep](docs/workstation-v0.8.png)

RadioTwin-6G V0.8 is a browser workstation for exploring wireless propagation. Compare free-space predictions with Sionna RT paths, follow a vehicle through a procedural urban intersection, and reproduce controlled frequency and transmitter-height experiments. ISAC integration is planned and awaits independent algorithm validation.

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

## Demo sequence

1. In **Free space**, move a radio node and check that distance, path loss and received power update together.
2. With the CUDA API, trace the default **Traffic** route. Move from sample 15 to sample 16 to see the direct path disappear, with the first arrival changing from 140.335 to 237.065 ns.
3. In **Offline**, open the committed frequency and height records. The frequency sweep shows 6.021 dB lower path power at 6 GHz than at 3 GHz, with the same first arrival. The height sweep shows how increased straight-line distance increases delay. The **Precomputed** status remains visible throughout.

## 中文说明

**面向智能交通与通感一体化的交互式三维无线传播仿真平台。** V0.8 提供自由空间解析计算、Sionna RT、车辆轨迹、参数对照实验和离线复核。使用 X 东、Y 北、Z 向上的米制坐标。没有 CUDA 时仍可运行自由空间模式，或使用纯前端 **Offline** 回读已保存的实验结果。ISAC 集成等待独立算法验收。

射线追踪采用程序化混凝土场景，材料和几何未经实测校准。轨迹回放展示离散位置的传播结果，速度用于换算采样时间。详见 [路线图](plan.md) 和 [进度记录](PROGRESS.md)。

## Dependencies

The browser application uses React and Three.js (MIT) and Lucide icons (ISC, with MIT-licensed Feather portions). The backend uses FastAPI and Pydantic (MIT), Uvicorn (BSD-3-Clause), Sionna RT (Apache-2.0), Mitsuba (BSD-3-Clause) and Dr.Jit (BSD-3-Clause). The development tools include Vite (MIT), TypeScript and Playwright (Apache-2.0). Project licensing will be decided before the public release.
