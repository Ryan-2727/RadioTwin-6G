# References

## Propagation and radio geometry

1. NVIDIA, *Sionna RT: Technical Report*, describing the ray propagation solver, channel impulse responses and radio maps. [Technical report](https://nvlabs.github.io/sionna/rt/tech-report/) · [arXiv:2504.21719](https://arxiv.org/abs/2504.21719).
2. OpenStreetMap contributors, geographical data under ODbL 1.0. [Data attribution and license](https://www.openstreetmap.org/copyright). The exact geometry inputs and derivations used here are identified in the [road data archive](../data/road-benchmarks/README.md).
3. PROJ, *Geocentric to topocentric conversion*, reference for the local ENU coordinate convention. [Documentation](https://proj.org/en/stable/operations/conversions/topocentric.html).

## OFDM sensing and detection

4. K. M. Braun, *OFDM Radar Algorithms in Mobile Communication Networks*, doctoral dissertation, Karlsruhe Institute of Technology, 2014. Reference for the OFDM range–Doppler model. [KIT publication](https://publikationen.bibliothek.kit.edu/1000038892).
5. H. Rohling, “Radar CFAR Thresholding in Clutter and Multiple Target Situations,” *IEEE Transactions on Aerospace and Electronic Systems*, AES-19(4), pp. 608–621, 1983. Reference for ordered-statistic CFAR. [DOI: 10.1109/TAES.1983.309350](https://doi.org/10.1109/TAES.1983.309350).
6. [6G-ISAC-Lab](https://github.com/Ryan-2727/6G-ISAC-Lab), Phase 5, [commit `02272eb`](https://github.com/Ryan-2727/6G-ISAC-Lab/commit/02272eb), project-specific upstream implementation of the high-mobility operators. Its algorithms were integrated and independently exercised within the RadioTwin-6G numerical tests.

The references identify the model and upstream software foundations. This repository's experiments and numerical results are recorded in [research methodology](research-methodology.md) and the associated versioned reports.
