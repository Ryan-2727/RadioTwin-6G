# Controlled link comparisons

Both runs use the procedural urban intersection, V-polarized isotropic TX and RX, 30 dBm transmit power, direct paths and one specular bounce. TX starts at `(-30, -12, 18)` m and RX stays at `(3, 4, 2)` m in the project's east, north, up coordinates. Sionna RT 2.2.1 ran on the RTX 4060 Laptop GPU using Mitsuba 3.9.1, Dr.Jit 1.5.0 and `cuda_ad_mono_polarized`. Each point uses seed 42 and 32,768 path samples. These runs use Python 3.11.8, NumPy 2.4.6 and SciPy 1.17.1. Coverage grids are outside the scope of these link sweeps.

| Sweep | Control | Observed endpoints |
| --- | --- | --- |
| [Carrier frequency](frequency.json) | Fixed 40.012 m straight-line separation | From 3 to 6 GHz, incoherent path power decreased from −43.749 to −49.770 dBm. First arrival remained 133.467 ns. |
| [TX height](height.json) | Fixed 3 GHz, TX X and Y, and RX coordinates | From 12 to 24 m, first arrival rose from 126.798 to 142.655 ns. Incoherent path power decreased from −43.332 to −44.231 dBm. |

With geometry fixed, the direct component follows the Friis frequency dependence and its one-way delay is unchanged. Raising TX over the tested interval increases its distance from RX, which explains the delay increase. The reported total power sums linear path powers before conversion to dBm. It includes reflected contributions and omits phase interference. Results depend on the idealized geometry, concrete material, antenna patterns and modeled propagation mechanisms. The runs provide controlled model comparisons for this intersection.

From the repository root, run `.\.venv-rt\Scripts\python.exe -m backend.verify_experiments`. The verifier checks direct-path gain and delay against independent formulas, checks delay from the length of each recorded polyline, recomputes summed path power and compares against the committed outputs. Comparison tolerances are 0.02 dB, 0.02 ns and 5 mm. Add `--write-reference` only when intentionally replacing both stored runs with newly computed results.
