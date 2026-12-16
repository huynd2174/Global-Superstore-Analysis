"""Shared chart style and helpers (Matplotlib/Seaborn, static PNG exports)."""

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.colors import LinearSegmentedColormap

# Categorical slots in fixed order (validated for colour-vision deficiency on a
# white surface). Entities keep their colour across every chart.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT_2, GRID, NEUTRAL = "#191919", "#666666", "#e6e6e6", "#b3b3b3"
BLUE, RED = "#257de0", "#ec4647"
MARKET_COLORS = dict(zip(["Asia Pacific", "Europe", "USCA", "LATAM", "Africa"], PALETTE))
CATEGORY_COLORS = dict(zip(["Technology", "Furniture", "Office Supplies"], PALETTE))
SEQUENTIAL = LinearSegmentedColormap.from_list("seq_blue", ["#cce3fd", "#6aabf1", "#257de0", "#1757ac", "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list("div_red_blue", ["#c42b2c", RED, "#efefef", BLUE, "#0f4a96"])


def set_style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.edgecolor": NEUTRAL, "axes.labelcolor": TEXT_2, "axes.titlecolor": TEXT,
        "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 24,
        "axes.labelsize": 10, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "xtick.color": TEXT_2, "ytick.color": TEXT_2, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "legend.frameon": False, "legend.fontsize": 9, "font.size": 10,
        "lines.linewidth": 2, "axes.prop_cycle": plt.cycler(color=PALETTE),
    })


def money(x, _pos=None):
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1e6:
        return f"{sign}${x / 1e6:.1f}M"
    if x >= 1e3:
        return f"{sign}${x / 1e3:.0f}K"
    return f"{sign}${x:.0f}"


def money_axis(ax, axis="y"):
    fmt = mticker.FuncFormatter(money)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def percent_axis(ax, axis="y", decimals=0):
    fmt = mticker.PercentFormatter(1.0, decimals=decimals)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def subtitle(ax, text):
    """Grey one-line takeaway under the title."""
    ax.text(0, 1.01, text, transform=ax.transAxes, color=TEXT_2, fontsize=9.5, va="bottom")


def save(fig, folder, name) -> Path:
    path = Path(folder) / f"{name}.png"
    fig.savefig(path)
    return path
