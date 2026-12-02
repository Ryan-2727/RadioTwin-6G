# RadioTwin-6G

**Interactive 3D Wireless Propagation and ISAC Research Platform**

![RadioTwin-6G v0.2 with live free-space link results and coverage in Chrome](docs/workstation-v0.2.png)

RadioTwin-6G is a browser workstation for exploring wireless propagation. In v0.2, a Python solver calculates free-space path loss, one-way delay and received power between two configurable radio nodes. A coverage map shows how received power varies across the receiver's horizontal plane in a procedural urban scene.

## Quick start

Install Python 3.11, Node.js 24 LTS (or a supported version in [package.json](frontend/package.json)), and a browser with WebGL 2.

Start the API from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

In a second terminal at the repository root, start the frontend:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open **http://127.0.0.1:5173**. On macOS and Linux, use `.venv/bin/python` and `npm` in place of the Windows paths and commands.

- Left-drag to orbit, scroll to zoom, or right-drag to pan.
- Use the viewport buttons for a top view, a perspective view, the ground grid, or camera framing.
- Select TX-01 or RX-01 in the object list or directly in the viewport. Edit X, Y and Z, then choose **Apply position** or press Enter.
- Set the transmitter frequency in GHz and power in dBm. The link metrics and coverage map update automatically after position or radio settings change.
- **Reset scene** restores the initial transmitter, receiver, radio settings, selection, grid, and camera.

On touch screens drag with one finger to orbit, pinch with two fingers to zoom, and move both fingers together to pan. On the focused canvas, arrow keys pan and `+` / `-` zoom. Camera presets and reset are available as keyboard-focusable buttons.

## Propagation model

The solver uses the Euclidean TX–RX distance, free-space path loss `20 log10(4πdf/c)` and one-way delay `d/c`, with `c = 299792458 m/s`. Both antennas have 0 dBi gain. At 3 GHz, 100 m and 30 dBm TX power, the result is 81.99 dB path loss, 333.56 ns delay and −51.99 dBm received power.

The map samples 48 × 48 cell centers at 3 m spacing and uses a fixed −90 to −30 dBm scale. Its height follows the receiver's Z coordinate. The analytical model assumes far-field free-space propagation and omits building blockage, reflections, and other system losses. The solver excludes distances below 1 m and leaves those coverage cells blank. The cutoff avoids the singularity and does not establish the far-field region of a real antenna.

The local API documents `POST /api/propagation` at **http://127.0.0.1:8000/docs**. Request coordinates are in meters, frequency in Hz, and transmit power in dBm. See [implementation details](PROJECT_PLAN.md#v02-实施与验收) for grid indexing and a reference request.

## Verification

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
cd frontend
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The browser tests run their own loopback API and serve the production build through Vite Preview. They use the project's `.venv` by default. Set `RADIO_PYTHON` to an absolute Python executable path to use another environment. To use installed Chrome on Windows, set `$env:RADIO_BROWSER_CHANNEL = 'chrome'` before running the tests.

## 中文说明

**面向智能交通与通感一体化的交互式三维无线传播仿真平台。** v0.2 在原创三维城市十字路口上接入 Python 自由空间解析模型。编辑 TX/RX 坐标、载频或发射功率后，工作台自动刷新三维距离、FSPL、单程时延、接收功率和 RX 高度处的覆盖热力图。X 向东，Y 向北，Z 为高度，单位为米。

覆盖图采用自由空间解析模型（未考虑建筑遮挡和反射）。后续阶段将验证 Sionna RT、车辆轨迹、可复现实验和 ISAC 算法。详见 [路线图](plan.md) 和 [进度记录](PROGRESS.md)。

## Dependencies

The browser application uses React and Three.js (MIT) and Lucide icons (ISC, with MIT-licensed Feather portions). The backend uses FastAPI and Pydantic (MIT) with Uvicorn (BSD-3-Clause). The development tools include Vite (MIT), TypeScript and Playwright (Apache-2.0). Project licensing will be decided before the public release.
