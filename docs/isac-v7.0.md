# OFDM ISAC v7.0

## Reproduce the numerical checks

Run from the repository root using the locked backend environments.

```powershell
New-Item -ItemType Directory -Force artifacts/v7-phase2 | Out-Null
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv\Scripts\python.exe -m backend.verify_isac_v7 --output artifacts/v7-phase2/cpu.json
.\.venv-rt\Scripts\python.exe -m backend.verify_isac_v7 --rt --output artifacts/v7-phase2/cuda.json
```

The reference run used Python 3.11.8, NumPy 2.4.6, Sionna RT 2.2.1, Mitsuba 3.9.1, Dr.Jit 1.5.0 and the RTX 4060 Laptop GPU with driver 610.88 and variant `cuda_ad_mono_polarized`. Positions use east, north and up in meters in the shared procedural scene. Radial speed is positive when approaching. The analytic target echo uses a 24 GHz carrier, 120 kHz subcarrier spacing and a 2.083 µs cyclic prefix. CUDA solves used seed 42 and up to 32,768 paths and samples per source.

## Processing choices

- Rectangular is the legacy window. The periodic Hann and Hamming tapers apply on both FFT axes and are normalized to unit coherent gain. Tapering lowers distant sidelobes, broadens the main lobe and correlates the noise bins. The FFT axes and their physical spacing stay fixed.
- Sub-bin estimates fit a parabola to the log powers at the peak and its two neighbors on each axis. Reported grid peaks are retained. No fit is applied on an edge or where adjacent values fail the local-peak check. With a noiseless target at 82 m and −11 m/s, Hann gave a grid peak of 78.071 m and −11.711 m/s and a fit of 82.117 m and −10.963 m/s. This fit estimates one peak within a grid cell without increasing physical resolution.
- CA, OS, GO and SO use the same 7 × 7 window with a 3 × 3 guard and 40 training cells. OS uses the 30th ascending training power. GO and SO use the greater or smaller of two equal half-window sums split by Doppler, with the same-row training cells split by range. Scales solve the noise-only false-alarm probability for independent unit-mean exponential powers. The assumed distribution is exact for rectangular, unit-modulus processing under the model. Correlated tapered bins, nonconstant 16-QAM weights and clutter can change the observed rate.
- BPSK, QPSK and Gray-coded 16-QAM use unit average symbol energy. The analytic communication branch uses unitary FFTs and AWGN with variance $1/[(E_b/N_0)\log_2 M]$ per complex value, excluding CP overhead. Sensing uses either division by each known symbol (ZF) or multiplication by its complex conjugate (MF). The latter weights a 16-QAM symbol's response by its instantaneous energy.
- Road MTI removes the complex slow-time per-subcarrier mean after ZF and before the FFT. The legacy hard suppression clears the zero-Doppler power row after the FFT. For rectangular processing their nonzero-Doppler bins agree to floating-point precision. Both suppress vehicles in the zero-Doppler cell. CFAR excludes the zero-Doppler training row for both conditions.

At nominal Pfa 0.001 the seeded IID noise check used 327,680 cells. In the adjacent-interferer control, the background power was 1, the weaker CUT power was 18, and a strong target of power 100 was two columns away in the training ring.

| CFAR | False alarms | Rate | Weak peak reported |
| --- | ---: | ---: | --- |
| CA | 312 | 0.000952 | No |
| OS | 306 | 0.000934 | Yes |
| GO | 324 | 0.000989 | No |
| SO | 341 | 0.001041 | Yes |

Road truth-bin hits use the same 32 seed-matched trials per condition, seeds 20261203–20261234 and echo SNR −16 dB. X is the eastward coordinate. Array values are simulation counts.

| Vehicle X | Radial velocity | Clean | Clutter | Hard DC suppression | Complex MTI |
| --- | ---: | ---: | ---: | ---: | ---: |
| −6 m | −0.295 m/s | 31 | 32 | 0 | 0 |
| 18 m | −5.942 m/s | 32 | 0 | 32 | 32 |
| 24 m | −6.755 m/s | 0 | 0 | 0 | 0 |

## RT-coupled models

`POST /api/ray-tracing` and `/api/experiments/link` accept `max_depth` (1–3), `diffraction` and `include_channel_metrics`. An enhanced response provides coherent carrier power $P_{TX}+20\log_{10}|\sum a_i|$ in dBm and RMS delay spread in ns, calculated as the weighted standard deviation of path delays with weights $|a_i|^2$. Coherent power is carrier-specific and can vary with phase. The wedge option uses shared-vertex box meshes so the solver recognizes adjacent faces. The default uses the same original box representation and first-order solver settings as v6.

`POST /api/isac/ofdm/joint` takes optional `rt_channel` with `tx`, `rx`, `tx_pattern`, `max_depth` and `diffraction`. The 24 GHz solve uses a 0 dBm reporting reference for its link metrics. The communication model forms $H[k]=\sum_i a_i e^{-j2\pi k\Delta f(\tau_i-\tau_0)}$ using the exported complex amplitudes and first-arrival timing. It uses circular frequency-domain multiplication, rejects excess delay above the CP, and divides the received subcarriers by an LS estimate from an independent full-band unit pilot. The pilot and payload use independent AWGN with Eb/N₀ referenced to mean received subcarrier energy. Two-way sensing targets in this mode still use analytic echoes.

`POST /api/isac/ofdm/road` accepts `include_mti` and `clutter_source: "rt"`. The solver disables LoS and places the receive port at the transmit position. Static returns keep their full round-trip delays and phases. The API exports complex coefficients and the amplitude scale that sets their summed path power to the unit vehicle-reference power. This enables a controlled test against procedural point scatterers, with the moving vehicle still modeled analytically.

For TX `(-7, 35, 13)` m and RX `(18, 3, 2)` m at 24 GHz and 30 dBm, one, three, and three-with-diffraction depths yielded 3, 7 and 126 paths respectively. The wedge run had 119 paths with diffraction. Coherent power was −64.203, −63.875 and −63.082 dBm, with RMS delay spreads of 21.105, 28.072 and 28.378 ns. The independent verifier recomputed delay from each path's polyline and rederived both metrics from the exported complex coefficients. At depth three without diffraction, 16-QAM had 0 errors in 131,072 bits without noise and 15,908 errors with a 4 dB receive-referenced pilot and payload. The collocated radar solve returned ground and building reflections at 86.727 and 416.955 ns. In the X = 18 m example, the RT-clutter zero-Doppler power fraction fell from 0.3946 to approximately $3.35\times10^{-32}$ after MTI.

Default requests retain the v2/v4/v6 result fields and numerical models. The separate legacy verification reports reproduced byte for byte on the reference Windows environment. New options and derived values appear when enabled. Results apply to the idealized geometry, calibrated noise convention and stated case. The experiments do not establish material accuracy, receiver calibration, target RCS or performance against field measurements.
