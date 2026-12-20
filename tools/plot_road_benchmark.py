"""Rebuild the benchmark figures from the exported joint results."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from run_road_benchmark import MANIFEST


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Output directory from run_road_benchmark.py")
    folder = parser.parse_args().run
    cases = json.loads(MANIFEST.read_bytes())["cases"]
    results = [json.loads((folder / f"{case['scene_id']}.json").read_bytes()) for case in cases]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    link_figure, link_axes = plt.subplots(1, len(cases), figsize=(11.2, 3.2), layout="constrained", sharey=True)
    radar_figure, radar_axes = plt.subplots(1, len(cases), figsize=(11.2, 3.2), layout="constrained", sharey=True)
    for case, result, link, radar in zip(cases, results, link_axes, radar_axes, strict=True):
        samples = result["samples"]
        times = [row["time_s"] for row in samples]
        for side, color, label in (("baseline", "#265d96", "Station A"), ("comparison", "#b44a22", "Station B")):
            values = [float("nan") if row[side]["snr_db"] is None else row[side]["snr_db"] for row in samples]
            link.step(times, values, where="post", color=color, linewidth=1.6, label=label)
        link.axhline(result["communication"]["coverage_threshold_db"], color="#555555", ls="--", lw=1, label="Coverage threshold")
        link.grid(axis="y", color="#d9e1e7", linewidth=0.7)
        link.set(xlabel="Time (s)", title=case["name"])

        sample = samples[case["spectrum_sample"]]
        sensing = sample["baseline"]["sensing"]
        spectrum = sensing["spectrum"]
        heatmap = radar.pcolormesh(spectrum["range_m"], spectrum["velocity_m_s"], spectrum["relative_power_db"],
                                   shading="nearest", vmin=-45, vmax=0, cmap="viridis")
        for target in sensing["targets"]:
            radar.scatter(target["range_m"], target["radial_velocity_m_s"], s=34, marker="+", lw=1.2,
                          color="white" if target["direct_visible"] else "#ffae82", zorder=2)
        radar.set(xlim=(0, spectrum["range_m"][-1]), xlabel="Range (m)",
                  title=f"{case['name']} · {sample['time_s']:.2f} s")

    link_axes[0].set_ylabel("Communication SNR (dB)")
    link_axes[0].legend(fontsize=8, loc="lower left")
    link_figure.savefig(folder / "communication.png", dpi=180)
    radar_axes[0].set_ylabel("Radial velocity (m/s)")
    radar_figure.colorbar(heatmap, ax=radar_axes, label="Power relative to peak (dB)", shrink=0.9)
    radar_figure.savefig(folder / "range-doppler.png", dpi=180)
    plt.close(link_figure)
    plt.close(radar_figure)


if __name__ == "__main__":
    main()
