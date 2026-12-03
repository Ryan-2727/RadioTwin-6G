# Changelog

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
