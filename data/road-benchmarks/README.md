# Mapped-road research evidence

This directory contains the numerical inputs and outputs for the mapped-road experiments. These records are archived simulations and geometry inputs. The RT outputs were computed with Sionna RT on an RTX 4060 Laptop GPU; the OFDM results use the analytical or time-domain models identified in each record.

| Directory | Content |
| --- | --- |
| [`corridors/`](corridors/) | Four frozen sites and trajectories, each with 3 GHz RT deployment paths and the associated 24 GHz analytic sensing result |
| [`arrays/`](arrays/) | Two-element TX/RX configurations, complex CFRs, codebook results and enhanced OFDM processing inputs/outputs |
| [`clutter/`](clutter/) | 24 GHz static RT reflection CIRs and matched-condition summaries |
| [`mobility/`](mobility/) | V10.3 ICI speed sweeps and two-path NLOS comparisons |
| [`sources/`](sources/) | Geometry-only extracts from the original OSM responses plus source fingerprints and attribution |
| [`protocol/`](protocol/) | Original site-selection protocol summaries, timestamps recorded locally, and the Basel and Martigny decision records |
| [`uncertainty/`](uncertainty/) | Twenty-seed paired sensitivity, four building-height perturbation geometry/RT records and their summary |

The frozen [input configurations](../../examples/research-v4.0/) contain coordinates, thresholds, map digests and seeds. The [SHA-256 manifest](SHA256SUMS.txt) covers all JSON records in this archive. Older recordings retain their original byte representation. All source and deployment inputs are read-only to the replay command.

## Reproduce

From the repository root, with the CPU requirements installed, run:

```powershell
python -m tools.reproduce_road_study artifacts/mapped-road-replay
```

This checks every file digest, reconstructs the OSM corridor geometry, verifies the documented Basel abstention, recalculates all paired site scores, validates the array beam powers directly from the complex CFR, and replays the sensing experiments. It also reruns the twenty-seed sensitivity analysis and replays the archived height perturbations. Discrete results and metadata must match. Geometry reconstruction allows a one-micrometre absolute tolerance for ENU coordinates and the same absolute tolerance for other floating-point geometry fields; replayed numerical results retain the stricter `1e-10` absolute and `1e-9` relative tolerance. The output report identifies results that also match the archived bytes.

To regenerate the two sensitivity analyses independently:

```powershell
python -m tools.run_road_uncertainty --output artifacts/uncertainty/seed-sensitivity.json
# In the CUDA environment:
python -m tools.run_road_uncertainty --height --output artifacts/uncertainty/height-sensitivity.json
```

See the [research methodology](../../docs/research-methodology.md) for the experimental assumptions and [road reproducibility guide](../../docs/research-review.md) for individual commands.

## Geographic data provenance

The OSM input and derivative geographic data are provided under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) with attribution to [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The historical Oakland geometry input is in [`examples/west-oakland`](../../examples/west-oakland/README.md); the Swiss sources came from [Swiss Overpass](https://overpass.osm.ch/).

[`sources/index.json`](sources/index.json) records each original response SHA-256, extract SHA-256, endpoint and the source-provided snapshot label. The geometry extracts contain the roads and buildings consumed by the importer, excluding unrelated OSM tags such as contact details. The original response bytes remain in the local research archive. The sanitized extracts are separately hashed and recreate the stored geometric fields and site selections. The upstream snapshot label `119300` is preserved as returned by the service and does not establish a calendar timestamp. Local decision timestamps document the recorded evaluation sequence but do not provide third-party timestamp certification.
