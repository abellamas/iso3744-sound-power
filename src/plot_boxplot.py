"""Box plot of the 27 single-microphone L_WA values (9 mics x 3 takes, 50 Hz-10 kHz) per tool + global surface-average L_WA."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import FIG, TOOLS as CFG_TOOLS
from tool_sheet import calib_k, surface_weights, bg_final_mic, measure, k1
from utils import A_WEIGHTING
from global_levels import overall

OUT = FIG / "boxplot_mics.png"
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman'], 'mathtext.fontset': 'stix', 'font.size': 9})
TOOLS = [(t["prefix"], t["label"]) for t in CFG_TOOLS]
K, w = calib_k(), surface_weights()
bgmic = bg_final_mic(K)                                                  # (9, 31) background per mic
bg = 10 * np.log10((w[:, None] * 10 ** (bgmic / 10)).sum(axis=0))
aw = np.array(list(A_WEIGHTING.values()))
S = 10 * np.log10(4 * np.pi)
data, lpa = [], []
for prefix, _ in TOOLS:
    dbfs, f = measure(prefix)
    sel = (f >= 50) & (f <= 10000)
    spl = dbfs + K[None, :, None]                                       # (3, 9, 31)
    lwi = spl - k1(spl - bgmic[None]) + S                               # per mic, own background (as sigma_omc)
    data.append([overall(lwi[t, i][sel], aw[sel]) for t in range(3) for i in range(9)])
    st = 10 * np.log10((w * 10 ** (spl / 10).transpose(0, 2, 1)).sum(axis=2))   # (3, 31) surface L'p per take
    ga = np.array([overall((s_ - k1(s_ - bg) + S)[sel], aw[sel]) for s_ in st])
    lpa.append(10 * np.log10(np.mean(10 ** (ga / 10))))
    q = np.percentile(data[-1], [0, 25, 50, 75, 100])
    print(f"{prefix}: min {q[0]:.2f} Q1 {q[1]:.2f} med {q[2]:.2f} Q3 {q[3]:.2f} max {q[4]:.2f} L_WA {lpa[-1]:.2f}")
for v, e in zip(lpa, [t["expect"][1] for t in CFG_TOOLS]):
    assert abs(v - e) < 0.05, (v, e)

# two figures, tools grouped by level, same y span (dB) in both so box heights compare
GROUPS = {"loud": [0, 1], "quiet": [2, 3]}     # con las 4 herramientas
if len(TOOLS) != 4:
    GROUPS = {"all": list(range(len(TOOLS)))}
span = lambda g: max(max(data[i]) for i in g) - min(min(data[i]) for i in g)
lim = lambda g: (min(min(data[i]) for i in g), max(max(data[i] + [lpa[i]]) for i in g))
W = 2 * np.ceil(max(lim(g)[1] - lim(g)[0] for g in GROUPS.values()) / 2) + 2     # window [dB], even
for name, g in GROUPS.items():
    fig, ax = plt.subplots(figsize=(3.27, 2.6))
    ax.boxplot([data[i] for i in g], widths=0.5, patch_artist=True, flierprops=dict(marker='o', ms=2, mfc='navy', mec='navy'),
               boxprops=dict(facecolor='#A6A6D2', edgecolor='navy'), whiskerprops=dict(color='navy'), capprops=dict(color='navy'),
               medianprops=dict(color='navy', lw=1.5), zorder=2)
    ax.hlines([lpa[i] for i in g], np.arange(len(g)) + 0.75, np.arange(len(g)) + 1.25, colors='#FF8C00', lw=1.6, zorder=3, label="$L_{WA}$ (surface average)")
    ax.set_xticks(range(1, len(g) + 1), [TOOLS[i][1] for i in g])
    lo, hi = lim(g)
    y0 = 2 * np.round((lo - (W - (hi - lo)) / 2) / 2); assert y0 <= lo and y0 + W >= hi, (y0, lo, hi)
    ax.set_ylim(y0, y0 + W)
    ax.set_ylabel("$L_{WA}$ [dB(A)]")
    ax.yaxis.set_major_locator(MultipleLocator(2))
    ax.grid(axis='y', lw=0.3, color='0.85', zorder=0); ax.set_axisbelow(True)
    ax.legend(fontsize=8, loc='upper right', frameon=False)
    fig.tight_layout()
    fig.savefig(OUT.with_name(f"boxplot_mics_{name}.png"), dpi=300)
    print(name, "ylim", y0, y0 + W)
