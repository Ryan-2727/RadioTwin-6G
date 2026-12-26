# Changelog

## 7.0.0 — research reproducibility and maintenance — 2026-12-26

- Added a checksummed mapped-road benchmark archive with geometry extracts, complex channels, clutter, high-mobility results and CPU replay checks.
- Validated recorded array coverage and codebook powers against the raw complex channel and clutter normalization against the archived CIR. Added paired seed and building-height sensitivity results.
- Organized the browser regression suites and recorded the reference CUDA dependency constraints.
- Consolidated research methods, limitations, citations and contributor attribution.

## 7.0.0 + Research V10.3 — 2026-12-20

- Integrated time-domain OFDM operators for inter-carrier interference, within-frame range walk and two-path LOS/NLOS experiments, based on 6G-ISAC-Lab Phase 5.
- Added a high-mobility benchmark and six numerical tests, with speed-sweep results and a fixed two-path obstruction comparison on mapped corridors.

## 7.0.0 + Research V10.2 — 2026-12-20

- Added 24 GHz monostatic RT static clutter tracing (`backend.mapped_corridor.trace_corridor_clutter`) and a four-condition clutter/MTI/2×2-beam benchmark (`backend.verify_road_clutter_beam`, verified on Zürich and Martigny with RTX 4060 CUDA and byte-identical CPU replay).
- Added a switchable Three.js view of extruded OSM buildings in Offline road review and fixed sightline culling when the selected sample or site changes.

## 7.0.0 + Research V10.1 — 2026-12-20

- Added optional v7.0 sensing processing (`window`, `cfar_mode`, `interpolate`, `modulation`, `receiver_mode`) to `backend.verify_road_joint` while preserving byte-identical legacy V2.0–V10.0 replay outputs when omitted.
- Added `backend.verify_road_arrays` for a 2×2 MIMO channel using two-element linear arrays at TX and RX, with codebook vs fixed broadside beam comparison (verified on Zürich and Martigny with CUDA RTX 4060).
- Added an interactive Offline ENU corridor plan view, synchronized route SNR chart, and optional SHA-256-verified OSM building footprint overlay in `RoadJointReview` (zero API requests offline).
- Added resumable, atomic multi-corridor batch runner `tools/run_road_batch.py` (roadmap v8.1) with interruption recovery, tamper detection and byte-identical single-run parity.
- Upgraded frontend `vite` from `8.1.5` to `8.4.4` (`npm audit` reports 0 vulnerabilities; offline cache reinstall verified) and extended CPU CI to lint `tools/` and verify road-joint replay & CSV interchange.

## 7.0.0 — 2026-12-03

- Unified scene geometry under `shared/scenes`, added `/api/capabilities` probing, scan cancellation, shared WebGL viewport reuse, interactive range–Doppler cell inspection, PNG export and 23-point road replay.
- Added periodic Hann/Hamming windowing, parabolic sub-bin interpolation, CA/OS/GO/SO-CFAR (with optimized OS-CFAR training buffer allocation), BPSK/QPSK/16-QAM, ZF/MF receivers, complex MTI clutter cancellation and optional CUDA RT CIR/clutter coupling.
- Archived research milestones V1.1–V10.0 local candidates (West Oakland, procedural intersection, analytic free-space, Bern, Zürich, Martigny, Basel abstention, CSV interchange and rollback rehearsal).

## 6.0.0 — 2026-12-03

- Added matched-noise comparisons of clean, stationary-clutter and zero-Doppler-suppressed road sensing.
- Verified restored moving-target detections and the loss of vehicles in the zero-Doppler bin.

## 5.0.0 — 2026-12-03

- Linked OFDM sensing to the shared urban buildings and eastbound route.
- Added geometric visibility, signed radial velocity, two-way delay and relative direct echo power.

## 4.0.0 — 2026-12-03

- Added a shared-frame OFDM experiment with a time-domain BPSK AWGN link, communication BER and joint JSON export.
- Verified noiseless recovery and simulated BER against the theoretical AWGN curve.

## 3.0.0 — 2026-12-03

- Added coherent point-target echoes, noise-only sensing and two-dimensional CA-CFAR.
- Verified cell false-alarm rates and exact-bin target detection across echo SNR.

## 2.0.0 — 2026-12-03

- Added a CPU OFDM sensing workspace for a simulated monostatic point target, with a range–Doppler spectrum, signed estimates, FFT grid spacing and JSON export.
- Added an independent OFDM baseline, four numerical checks and a reproducible two-factor experiment covering 192 target estimates.
- Extended the browser suite and CPU workflow to verify sensing and the existing propagation workbench.

## 1.0.0 — 2026-12-02

- First stable wireless propagation workstation. Includes free-space link and coverage analysis, CUDA ray tracing, quasi-static traffic snapshots, controlled link sweeps and offline review.
- Added runnable examples, architecture and verification notes, MIT licensing, dependency attribution and a recorded demonstration.
- Kept ISAC integration pending independent validation. Experimental geometry and materials remain idealized.

## 0.8.0 — 2026-12-02

- Added GitHub Actions CPU checks for the numerical model, build and browser behavior. Verified CUDA separately on Windows.
- Documented standalone, CPU and CUDA startup paths.

## 0.7.0 — 2026-12-02

- Added offline review of recorded sweeps, with provenance, format and numerical consistency checks.

## 0.5.0 — 2026-12-02

- Added repeatable carrier-frequency and TX-height sweeps, configuration import and JSON/CSV result export. ISAC work planned for 0.6 was deferred while the independent research project is in Phase 0.

## 0.4.0 — 2026-12-02

- Added a fixed eastbound vehicle route with discrete propagation samples and a building-shadow comparison.

## 0.3.0 — 2026-12-02

- Integrated Sionna RT for line-of-sight and first-order specular paths, CIR and estimated coverage.

## 0.2.0 — 2026-12-02

- Added the FastAPI free-space solver, link metrics and coverage grid.

## 0.1.0 — 2026-12-02

- Introduced the procedural 3D intersection, camera controls and editable radio nodes.
