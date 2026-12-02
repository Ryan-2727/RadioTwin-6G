# RadioTwin-6G

**Interactive 3D Wireless Propagation and ISAC Research Platform**

![RadioTwin-6G v0.1 running in Chrome](docs/workstation-v0.1.png)

RadioTwin-6G is a browser workstation for configuring wireless research scenes. The v0.1 workspace opens a procedural urban intersection where you can inspect a base station and a receiver, edit their positions in meters, and explore the environment using an interactive 3D camera. The propagation panel reports that radio calculations are inactive in this release.

## Quick start

Install Node.js 24 LTS (or a supported version in [package.json](frontend/package.json)) and use a browser with WebGL 2.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open **http://127.0.0.1:5173**. On macOS and Linux use `npm` in place of `npm.cmd`.

- Left-drag to orbit, scroll to zoom, or right-drag to pan.
- Use the viewport buttons for a top view, a perspective view, the ground grid, or camera framing.
- Select TX-01 or RX-01 in the object list or directly in the viewport. Edit X, Y and Z, then choose **Apply position** or press Enter.
- Set the transmitter frequency in GHz and power in dBm. These values stay in the current session.
- **Reset scene** restores the initial transmitter, receiver, radio settings, selection, grid, and camera.

On touch screens drag with one finger to orbit, pinch with two fingers to zoom, and move both fingers together to pan. On the focused canvas, arrow keys pan and `+` / `-` zoom. Camera presets and reset are available as keyboard-focusable buttons.

## Verification

From `frontend`:

```powershell
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The tests run a loopback Vite server and drive a real Chromium browser. To use installed Chrome on Windows, set `$env:RADIO_BROWSER_CHANNEL = 'chrome'` before running the tests.

## 中文说明

**面向智能交通与通感一体化的交互式三维无线传播仿真平台。** v0.1 提供原创城市十字路口、基站和接收机交互、米制坐标输入、轨道相机与重置。X 向东，Y 向北，Z 为高度。街道、道路标线和建筑物来自程序化几何。此版本仅支持场景配置与检查，传播结果区显示尚未启用。

后续阶段计划依次验证自由空间传播、Sionna RT、车辆轨迹、可复现实验和 ISAC 算法。详见 [项目计划](PROJECT_PLAN.md) 和 [进度记录](PROGRESS.md)。

## Dependencies

The browser application uses React and Three.js (MIT) and Lucide icons (ISC, with MIT-licensed Feather portions). The development tools include Vite (MIT), TypeScript and Playwright (Apache-2.0). Project licensing will be decided before the public release.
