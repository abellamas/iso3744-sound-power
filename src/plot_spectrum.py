"""Surface-average 1/3-octave spectrum of a tool vs. final background (figure for the report).
Reusable: plot_tool(file_prefix, label, out_png). Reuses the calculation helpers of tool_sheet.py."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import FIG, TOOLS as CFG_TOOLS
from tool_sheet import calib_k, surface_weights, bg_final_mic, measure, k1
from utils import A_WEIGHTING
from global_levels import overall

plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman'],
                     'mathtext.fontset': 'stix', 'font.size': 9, 'text.usetex': False})
HALF_TICKS = ['31.5', '63', '125', '250', '500', '1k', '2k', '4k', '8k', '16k']
LABELS = ['20', '25', '31.5', '40', '50', '63', '80', '100', '125', '160', '200', '250', '315', '400', '500', '630', '800',
          '1k', '1.25k', '1.6k', '2k', '2.5k', '3.15k', '4k', '5k', '6.3k', '8k', '10k', '12.5k', '16k', '20k']


def energy_mean(x, axis=0):
    return 10 * np.log10(np.mean(10 ** (x / 10), axis=axis))


def plot_tool(file_prefix, label, out_png, gray=False, half=False, expect=None, ylim=None):
    dbfs, f = measure(file_prefix)
    K, w = calib_k(), surface_weights()
    surf = lambda spl: 10 * np.log10((w[:, None] * 10 ** (spl / 10)).sum(axis=0))
    st = np.array([surf(d + K[:, None]) for d in dbfs])          # (3, 31) surface L'p per take
    bg = surf(bg_final_mic(K))                                    # (31,)
    lw = st - k1(st - bg) + 10 * np.log10(4 * np.pi)              # (3, 31) L_W per take and band
    dl = energy_mean(st) - bg
    mean, sd = energy_mean(lw), lw.std(axis=0, ddof=1)

    sel = (f >= 50) & (f <= 10000)
    aw = np.array(list(A_WEIGHTING.values()))
    gz = np.array([overall(t[sel]) for t in lw])                  # global L_WZ per take
    ga = np.array([overall(t[sel], aw[sel]) for t in lw])         # global L_WA per take
    lwz, lwa = energy_mean(gz), energy_mean(ga)
    print(f"{label}: L_WZ = {lwz:.2f} dB, L_WA = {lwa:.2f} dB(A)")
    print("Bands with dL < 6 dB [Hz]:", [float(x) for x in f[dl < 6]])
    if expect:   # (L_WZ, L_WA) from the Excel check
        assert abs(lwz - expect[0]) < 0.05 and abs(lwa - expect[1]) < 0.05, (lwz, lwa, expect)

    n = len(f)
    x = np.arange(n)
    xg = np.array([n + 1, n + 3 if half else n + 2])                                 # gap of one bar, then Z and A
    gm, gs = np.array([lwz, lwa]), np.array([gz.std(ddof=1), ga.std(ddof=1)])
    if half:   # half version: globals go in the report table, not plotted
        xg, gm, gs = xg[:0], gm[:0], gs[:0]
    col, ecol, lite = ('#707070', 'k', '#C8C8C8') if gray else ('navy', 'tab:orange', '#A6A6D2')   # lite = col at 35 % on white, no alpha
    if out_png is None:   # first pass: only the data range
        return np.min(np.r_[mean - sd, gm - gs]), np.max(np.r_[mean + sd, gm + gs])
    inr = (f >= 100) & (f <= 10000)
    fig, ax = plt.subplots(figsize=(3.27, 2.6) if half else (6.3, 2.9))
    ax.bar(x, mean, 0.8, color=np.where(inr, col, lite), zorder=2)
    for xi, m in zip(x[inr & (dl < 6)], mean[inr & (dl < 6)]):   # hatch only inside the ISO range
        ax.bar(xi, m, 0.8, fill=False, hatch='///', edgecolor='white', lw=0, zorder=3)
    ax.bar(xg, gm, 0.8, color=col, zorder=2)
    if not half:
        ax.axvline(n, color='0.5', ls=':', lw=0.8, zorder=1)
    ax.errorbar(np.r_[x, xg], np.r_[mean, gm], np.r_[sd, gs], fmt='none', ecolor=ecol, elinewidth=0.6 if half else 0.8, capsize=1 if half else 1.5, zorder=4)
    if half:   # ticks only at nominal octaves + Z, A; vertical grid at every band via minor ticks
        ax.set_xticks([LABELS.index(o) for o in HALF_TICKS], HALF_TICKS, fontsize=9)
        ax.set_xticks(list(x) + list(xg), minor=True)
        ax.tick_params(which='minor', length=0)
        for t in ax.get_xticklabels():
            t.set(rotation=0 if t.get_text() in 'ZA' else 45, ha='center' if t.get_text() in 'ZA' else 'right', rotation_mode='anchor')
    else:
        ax.set_xticks(list(x) + list(xg))
        ax.set_xticklabels(LABELS + ['Z', 'A'], rotation=45, ha='right', rotation_mode='anchor', fontsize=8)
        for t in ax.get_xticklabels()[-2:]:
            t.set(rotation=0, ha='center', fontsize=9)
    lim = ylim or (35, 5 * np.ceil((np.max(np.r_[mean + sd, gm + gs]) + 2) / 5))
    ax.set(xlim=(-0.7, (x[-1] if half else xg[-1]) + 0.7), xlabel='Frequency [Hz]', ylabel='$L_W$ [dB]', ylim=lim)
    ax.yaxis.set_major_locator(MultipleLocator(10 if half else 5))
    ax.yaxis.set_minor_locator(MultipleLocator(5)) if half else None
    ax.set_axisbelow(True)
    ax.grid(which='both', color='0.85', lw=0.3)
    if half:
        ax.xaxis.label.set_size(9), ax.yaxis.label.set_size(9), ax.tick_params(labelsize=9)
    hatch_h = Patch(facecolor=col, edgecolor='white', hatch='///', label='ΔL < 6 dB (reduced precision)')
    if not half:
        ax.legend(handles=[Patch(color=col, label=label), hatch_h], loc='upper left', ncol=2, fontsize=8, frameon=False)
    elif (inr & (dl < 6)).any():   # subfigure: tool name goes in the subcaption
        ax.legend(handles=[hatch_h], loc='upper left', fontsize=8, frameon=False, handlelength=1.2, handletextpad=0.4, borderaxespad=0.2)
    fig.tight_layout()
    out_png = Path(out_png)
    fig.savefig(out_png, dpi=300)
    if not half:
        fig.savefig(out_png.with_suffix('.pdf'))
    plt.close(fig)
    print("Saved", out_png)


if __name__ == '__main__':
    TOOLS = [(t["prefix"], t["sheet"], t["tag"], t["expect"]) for t in CFG_TOOLS]
    lim = (40, 90)   # common y range; data max is ~88.5 dB (TB550, 4k band incl. SD)
    for p, n, tag, ex in TOOLS:
        plot_tool(p, n, FIG / f"spectrum_{tag}_half.png", half=True, expect=ex, ylim=lim)
