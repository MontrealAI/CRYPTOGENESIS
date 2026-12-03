"""Render an optional publication figure from the output of model.py."""

import argparse
import json
from fractions import Fraction
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterSciNotation, LogLocator

HUES = ("#3d6d71", "#884a2b")


def make(data, lang, out):
    fr = lang == "fr"
    fig, (ax, load) = plt.subplots(
        1, 2, figsize=(12, 5.4), layout="constrained", width_ratios=[1, 1.2]
    )
    fig.patch.set_facecolor("#fbfaf7")
    for panel in (ax, load):
        panel.set_facecolor("#fbfaf7")
        panel.grid(axis="x", which="major", color="#d6d1c6", linewidth=0.7, zorder=0)
        panel.spines[["top", "right", "left"]].set_visible(False)
        panel.tick_params(axis="y", length=0)
    c = 299792458
    au = 149597870700
    sec = [300000 / c, 384400000 / c, au / c, 2.7 * au / c, 30 * au / c, 31557600]
    labels = [
        "300 km",
        "Lune, distance moyenne" if fr else "Mean lunar distance",
        "1 au",
        "2.7 au" if not fr else "2,7 au",
        "30 au",
        "1 année-lumière" if fr else "1 light-year",
    ]
    names = (
        ["1,00 ms", "1,28 s", "8,32 min", "22,5 min", "4,16 h", "1 an"]
        if fr
        else ["1.00 ms", "1.28 s", "8.32 min", "22.5 min", "4.16 h", "1 year"]
    )
    for i, (x, caption) in enumerate(zip(sec, names)):
        ax.hlines(i, 0.0001, x, color="#b9cdcc", lw=4)
        ax.scatter([x], [i], c=HUES[0], zorder=3)
        ax.annotate(
            caption,
            (x, i),
            xytext=(5, 0),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color="#34434a",
        )
    ax.set(
        yscale="linear",
        xscale="log",
        xlabel="Secondes, échelle logarithmique"
        if fr
        else "Seconds, logarithmic scale",
        yticks=range(6),
        yticklabels=labels,
        xlim=(0.0004, 4e9),
        ylim=(5.7, -0.6),
    )
    ax.set_title(
        "Propagation en aller simple" if fr else "One-way propagation",
        loc="left",
        pad=14,
        fontweight="bold",
    )
    records = data["workloads"]
    ids = [c["horizon"].title() for c in records[::2]]
    for i, (a, b) in enumerate(zip(records[::2], records[1::2])):

        def ratio(case):
            o = case["outputs"]
            return float(
                Fraction(o["wire_arrival_Bps"])
                / Fraction(o["duty_adjusted_service_Bps"])
            )

        u, v = ratio(a), ratio(b)
        load.hlines(i, u, v, color="#d4c9ba", lw=2)
        load.scatter(
            [u],
            [i],
            color=HUES[0],
            marker="o",
            zorder=2,
            label=("Charge basse" if fr else "Lower workload") if not i else None,
        )
        load.scatter(
            [v],
            [i],
            color=HUES[1],
            marker="D",
            zorder=2,
            label=("Charge haute" if fr else "Higher workload") if not i else None,
        )
    load.axvline(1, color="#372a42", lw=1.5, ls="--", label="Saturation")
    load.set_xscale("log")
    load.set_yticks(range(7), ids)
    load.set_ylim(7, -0.6)
    load.set_xlabel(
        "Octets entrants / capacité moyenne"
        if fr
        else "Incoming bytes / average link capacity"
    )
    load.set_title(
        "Charge du lien interdomaines" if fr else "Inter-domain link utilization",
        loc="left",
        pad=14,
        fontweight="bold",
    )
    load.legend(
        loc="upper center",
        bbox_to_anchor=(0.50, -0.16),
        ncols=3,
        fontsize=8,
        frameon=False,
    )
    for panel in (ax, load):
        panel.xaxis.set_major_locator(LogLocator(base=10, numticks=6))
        panel.xaxis.set_major_formatter(LogFormatterSciNotation())
        panel.tick_params(labelsize=9)
    fig.suptitle(
        "Limites physiques et hypothèses de trafic"
        if fr
        else "Physical limits and traffic assumptions",
        fontsize=17,
        fontweight="bold",
        x=0.016,
        ha="left",
    )
    fig.savefig(
        out,
        dpi=160,
        metadata={"Software": "Matplotlib; SOVEREIGN Ω scenario qualification"},
    )
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("results", type=Path)
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    data = json.loads(args.results.read_bytes())
    for language in ("en", "fr"):
        make(data, language, args.directory / f"capacity-{language}.png")
