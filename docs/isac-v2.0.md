# V2.0 OFDM sensing baseline

V2.0 adds a CPU simulation of an always-present point target observed by a colocated transmitter and receiver. Use **ISAC → Run OFDM simulation** to inspect the range–Doppler spectrum and compare the peak with the configured target. **Export OFDM JSON** includes the input configuration, axes, every displayed search bin, waveform constants, result metadata and peak indices. The source is `analytic` and the model ID is `ofdm-monostatic-point-target-v1`.

![V2.0 ISAC workspace with a computed single-target spectrum](workstation-v2.0-isac.png)

## Observation model

The transmitted data grid $X[k,m]$ holds unit-magnitude BPSK symbols on $N$ consecutive subcarriers and $M$ OFDM symbols. The frequency-domain echo after perfect synchronization and CP removal is

```text
Y[k,m] = X[k,m] exp(−j 2π k Δf τ) exp(+j 2π m Ts fD) + W[k,m]
τ = 2R/c,  fD = 2v/λ,  λ = c/fc
```

The unit complex reflection coefficient fixes the echo power before noise. $R$ is range in meters, $v$ is radial velocity in m/s, and positive $v$ means approaching. $W$ is optional circular complex Gaussian noise. Its real and imaginary terms each have variance $10^{-\mathrm{SNR}/10}/2$ relative to the unit echo. The waveform and noise generator use NumPy's default RNG with seed `20261203`. Subcarrier spacing $\Delta f$ is 120 kHz, carrier frequency $f_c$ is 24 GHz, and the CP is one quarter of the useful symbol time. The interval $T_s = 1.25/\Delta f$ includes the CP. [Braun, OFDM Radar Algorithms in Mobile Communication Networks, §3.2](https://publikationen.bibliothek.kit.edu/1000038892)

Divide the echo by the known symbols, apply an $N$-point IFFT over subcarriers and an $M$-point FFT over slow time, then center the signed Doppler axis. The estimator uses a rectangular window and the original FFT grid.

```text
Range bin spacing     ΔR = c/(2 N Δf)
Velocity bin spacing  Δv = λ/(2 M Ts)
```

Range periodicity is $c/(2\Delta f)$, about 1,249 m. The CP limits the ideal echo model to about 312 m. Slow-time sampling yields an unambiguous velocity interval of approximately ±300 m/s. Inputs are limited to 1–250 m and ±30 m/s. At 30 m/s, the ratio of Doppler magnitude to subcarrier spacing is about 0.04. The estimator searches the modeled interval plus the boundary bins needed to retain its nearest cell centers. The spectrum uses power relative to that search peak. The JSON clips values below −120 dB, and the color scale clips below −45 dB. Rows index increasing velocity, columns index increasing range, and the browser draws positive velocity up.

The model assumes constant range and Doppler over the observation, negligible within-symbol Doppler interference, a flat normalized target response and perfect timing. It omits clutter, self-interference, buildings, multipath and hardware impairments. SNR is per frequency-domain echo sample. The peak-magnitude estimator always returns a result for the assumed target and can pick the wrong bin in noise. There is no detection threshold, multiple-target resolution claim, or verified communications link. The simulation uses a separate round-trip echo model from the one-way propagation workspace.

## Independent experiment

```powershell
.\.venv\Scripts\python.exe -m unittest backend.tests.test_isac -v
.\.venv\Scripts\python.exe -m backend.verify_isac --output docs/isac-v2.0-verification.json
```

The tests derive expected bins independently of the FFT output and check an off-grid sidelobe against the closed form for a rectangular-window tone. The experiment varies occupied bandwidth and observation length separately while keeping the same 48 seeded targets (25–180 m and −24 to +24 m/s), carrier, spacing and noiseless condition. All 192 target estimates fell within half their respective FFT bin plus $10^{-10}$ in the corresponding unit on both axes. The table records quantization error for this target set.

| Subcarriers × symbols | Bandwidth (MHz) | Observation (ms) | Range bin (m) | Velocity bin (m/s) | Range RMSE (m) | Velocity RMSE (m/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 × 128 | 7.68 | 1.333 | 19.518 | 4.684 | 6.081 | 1.410 |
| 64 × 256 | 7.68 | 2.667 | 19.518 | 2.342 | 6.081 | 0.659 |
| 128 × 128 | 15.36 | 1.333 | 9.759 | 4.684 | 2.646 | 1.410 |
| 128 × 256 | 15.36 | 2.667 | 9.759 | 2.342 | 2.646 | 0.659 |

The complete target list, software versions, seeds and results are in the [verification record](isac-v2.0-verification.json).
