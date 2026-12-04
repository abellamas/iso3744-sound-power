"""Numbers, LaTeX tables and figures for the report: results per tool, uncertainty, annexes, background figure.
Reuses tool_sheet.py. Writes Tablas/*.tex and Figures/*.png."""
import sys
from itertools import combinations
from pathlib import Path
import numpy as np
import soundfile as sf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import MEDIA, FIG, TABLES as TAB, TOOLS as CFG_TOOLS
from tool_sheet import calib_k, surface_weights, bg_final_mic, measure, k1
from spectrum import leq_bands
from utils import A_WEIGHTING, SIGMA_R0
from global_levels import overall
from plot_spectrum import HALF_TICKS, LABELS

TOOLS = [(t["prefix"], t["tex"]) for t in CFG_TOOLS]
EXPECT = {t["prefix"]: t["expect"] for t in CFG_TOOLS}
DECL = {t["prefix"]: t["decl"] for t in CFG_TOOLS}
SIG_MIN, SIG_A = 0.5, 1.5
S = 4 * np.pi
NEG = lambda s: s.replace("-", "{-}").replace(",", "{,}")   # inside $...$: no extra space after the decimal comma
c10 = lambda x: f"{x:.2f}".replace(".", ",")
c1 = lambda x: f"{x:.1f}".replace(".", ",")
em = lambda x, axis=0: 10 * np.log10(np.mean(10 ** (x / 10), axis=axis))


def w_surf(bg, w):
    return 10 * np.log10((w[:, None] * 10 ** (bg / 10)).sum(axis=0))


def bg_mic(prefix, K):
    """Background, energetic mean of 3 takes per mic [dB SPL, Z], (9, 31)."""
    spl = []
    for t in (1, 2, 3):
        L = []
        for i in range(1, 10):
            x, fs = sf.read(MEDIA / f"{prefix}_toma_{t}_mic_{i}.wav")
            L.append(leq_bands(x[:, 0] if x.ndim > 1 else x, fs)[1])
        spl.append(np.array(L) + K[:, None])
    return em(np.array(spl)), np.array(spl)


def lw_subset(spl, bgm, idx, w=None):
    """L_W per take and band [dB] for the mic subset idx (ISO 3744 eq. 14, K1 per band, K2 = 0). spl (3, 9, 31).
    w = None gives equal weights (simple average), else the segment weights renormalised on the subset."""
    idx = list(idx)
    wt = np.ones(len(idx)) / len(idx) if w is None else np.asarray(w)[idx] / np.asarray(w)[idx].sum()
    surf = lambda x: 10 * np.log10((wt[:, None] * 10 ** (x[..., idx, :] / 10)).sum(axis=-2))
    st, bg = surf(spl), surf(bgm)
    return st - k1(st - bg) + 10 * np.log10(S), st


def write(name, text):
    (TAB / name).write_text(text, encoding="utf-8")


def main():
    K, w = calib_k(), surface_weights()
    bgm = bg_final_mic(K)
    bgi, _ = bg_mic("ruido_inicial", K)
    _, bg_takes = bg_mic("ruido_final", K)   # (3, 9, 31) final background per take
    aw = np.array(list(A_WEIGHTING.values()))
    R = {}
    for pre, name in TOOLS:
        dbfs, f = measure(pre)
        sel = (f >= 50) & (f <= 10000)
        spl = dbfs + K[None, :, None]
        lw, st = lw_subset(spl, bgm, range(9), w)                       # main method (area weighted)
        gA = np.array([overall(x[sel], aw[sel]) for x in lw])
        gZ = np.array([overall(x[sel]) for x in lw])
        lwA, lwZ = em(gA), em(gZ)
        assert abs(lwZ - EXPECT[pre][0]) < 0.05 and abs(lwA - EXPECT[pre][1]) < 0.05, (pre, lwZ, lwA)
        mi = int(np.argmax([overall(em(spl[:, i, :])[sel], aw[sel]) for i in range(9)]))
        lpA = overall(em(st)[sel], aw[sel])                             # L'pA, surface average before K1
        lpc = spl[:, mi, :] - k1(spl[:, mi, :] - bgm[mi])               # max-level mic, background corrected
        somc_b = lpc.std(axis=0, ddof=1)
        somc_A = np.std([overall(x[sel], aw[sel]) for x in lpc], ddof=1)
        U = 2 * np.hypot(SIG_A, max(somc_A, SIG_MIN))
        dl = em(st) - w_surf(bgm, w)
        s0 = np.array([SIGMA_R0.get(float(x), 3.0 if 50 <= x < 100 else np.nan) for x in f])
        Ub = 2 * np.hypot(s0, np.maximum(somc_b, SIG_MIN))
        R[pre] = dict(f=f, lwb=em(lw), dl=dl, Ub=Ub, lwA=lwA, lwZ=lwZ, sdA=gA.std(ddof=1), lpA=lpA, mic=mi + 1, somc=somc_A,
                      U=U, spl=spl, lw=lw, st=st, sel=sel)
        print(f"{pre}: L'pA {lpA:.2f} LWZ {lwZ:.2f} LWA {lwA:.2f} sd {gA.std(ddof=1):.2f} mic M{mi + 1} somc {somc_A:.3f} U {U:.2f}")
        assert abs(U - 3.16) < 0.01
    f = R[TOOLS[0][0]]["f"]
    sel = (f >= 50) & (f <= 10000)

    # ---- results tables ----
    rows = [f"{n} & {c1(R[p]['lpA'])} & {c1(R[p]['lwZ'])} & {c1(R[p]['lwA'])} & {c10(R[p]['sdA'])} \\\\" for p, n in TOOLS]
    write("resultados_globales.tex", "\\begin{tabular}{lcccc}\n\\toprule\nHerramienta & $L'_{pA}$ [dB(A)] & $L_{WZ}$ [dB(Z)] & $L_{WA}$ [dB(A)] & $s(L_{WA})$ [dB] \\\\\n\\midrule\n"
          + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    # transpuesta (herramientas como columnas); sigma_R0 = SIG_A es igual en todas y va en el caption
    vals = [(f"M{R[p]['mic']}", c10(R[p]['somc']), c10(max(R[p]['somc'], SIG_MIN)),
             c10(np.hypot(SIG_A, max(R[p]['somc'], SIG_MIN))), c1(R[p]['U'])) for p, _ in TOOLS]
    labs = ["Micr\\'ofono de mayor nivel", "$\\sigma_{omc}$ medido [dB]", "$\\sigma_{omc}$ usado [dB]", "$\\sigma_{tot}$ [dB]", "$U$ [dB]"]
    rows = [l + " & " + " & ".join(v[i] for v in vals) + " \\\\" for i, l in enumerate(labs)]
    write("incertidumbre.tex", "\\begin{tabular}{l" + "c" * len(CFG_TOOLS) + "}\n\\toprule\n & TB550 & Skil 6555 & Skil 2211 & Dremel 395 \\\\\n\\midrule\n"
          + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    rows = []
    for p, n in TOOLS:
        d = DECL[p]
        rows.append(f"{n} & {c1(R[p]['lwA'])} $\\pm$ {c1(R[p]['U'])} & " + (f"{c1(d[0])} $\\pm$ {d[1]}" if d else "no declara") + " & "
                    + (f"${NEG(c1(R[p]['lwA'] - d[0]))}$" if d else "--") + " \\\\")
    write("comparacion_declarados.tex", "\\begin{tabular}{lccc}\n\\toprule\nHerramienta & \\makecell{$L_{WA}$ medido $\\pm U$\\\\{}[dB(A)]} & \\makecell{$L_{WA}$ declarado $\\pm K$\\\\{}[dB(A)]} & \\makecell{Diferencia\\\\{}[dB]} \\\\\n\\midrule\n"
          + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

    # ---- annexes ----
    fmt = lambda x: str(x).replace(".0", "").replace(".", ",")
    sf_ = w_surf(bgm, w)   # final background on the surface, the only one used (K1)
    lines = []
    for k, fk in enumerate(f):
        cells = []
        for p, _ in TOOLS:
            r = R[p]
            cells.append(f"{c1(r['lwb'][k])}{'$^{*}$' if r['dl'][k] < 6 else ''} & " + (c1(r['Ub'][k]) if not np.isnan(r['Ub'][k]) else "--"))
        lines.append(f"{fmt(float(fk))} & " + " & ".join(cells) + f" & {c1(sf_[k])} \\\\")
    write("lw_bandas.tex", "\\begin{tabular}{rccccccccc}\n\\toprule\n & \\multicolumn{2}{c}{TB550} & \\multicolumn{2}{c}{Skil 6555} & \\multicolumn{2}{c}{Skil 2211} & \\multicolumn{2}{c}{Dremel 395} & Fondo \\\\\n"
          "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9}\\cmidrule(lr){10-10}\n$f$ [Hz] & " + " & ".join(["\\makecell{$L_W$\\\\{}[dB]} & \\makecell{$U$\\\\{}[dB]}"] * 4) + " & \\makecell{$L_p$\\\\{}[dB]} \\\\\n\\midrule\n"
          + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")

    # ---- background figure: final background, bars like spectrum_*_half.png, +-1 SD between the 3 takes ----
    n = len(f)
    tk = np.array([w_surf(x, w) for x in bg_takes])
    inr = (f >= 100) & (f <= 10000)
    fig, ax = plt.subplots(figsize=(3.27, 2.6))
    ax.bar(np.arange(n), sf_, 0.8, color=np.where(inr, 'navy', '#A6A6D2'), zorder=2)
    ax.errorbar(np.arange(n), sf_, tk.std(axis=0, ddof=1), fmt='none', ecolor='tab:orange', elinewidth=0.6, capsize=1, zorder=4)
    ax.set_xticks([LABELS.index(o) for o in HALF_TICKS], HALF_TICKS, fontsize=9)
    ax.set_xticks(range(n), minor=True)
    ax.tick_params(which='minor', length=0)
    for t in ax.get_xticklabels():
        t.set(rotation=45, ha='right', rotation_mode='anchor')
    ax.set(xlim=(-0.7, n - 0.3), xlabel='Frequency [Hz]', ylabel='$L_{Zeq}$ [dB]', ylim=(0, 70))
    ax.xaxis.label.set_size(9), ax.yaxis.label.set_size(9), ax.tick_params(labelsize=9)
    ax.yaxis.set_major_locator(MultipleLocator(10)); ax.yaxis.set_minor_locator(MultipleLocator(5))
    ax.grid(which='both', color='0.85', lw=0.3); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(FIG / "ruido_fondo.png", dpi=300); plt.close(fig)
    print("bg max (level+SD):", round(float((sf_ + tk.std(axis=0, ddof=1)).max()), 1))
    print("bg surface 50-10k Z/A:", round(overall(sf_[sel]), 2), round(overall(sf_[sel], aw[sel]), 2),
          "min/max", round(float(sf_.min()), 1), round(float(sf_.max()), 1))

    # ---- worked example at 1 kHz, TB550 ----
    r = R[TOOLS[0][0]]
    k0 = list(f).index(1000)
    print("1 kHz TB550: Lp,i take 1", np.round(r["spl"][0, :, k0], 1), "\n surface mean", round(float(em(r["st"][:, k0])), 2), "bg", round(float(sf_[k0]), 2),
          "dL", round(float(r["dl"][k0]), 2), "K1", round(float(k1(np.array(r["dl"][k0]))), 2), "LW/take", np.round(r["lw"][:, k0], 2),
          "LW mean", round(float(r["lwb"][k0]), 2), "U", round(float(r["Ub"][k0]), 2))
    print("bands dL<6 in 100-10k:", {p: [float(x) for x in f[(R[p]['dl'] < 6) & (f >= 100) & (f <= 10000)]] for p, _ in TOOLS})


if __name__ == "__main__":
    main()
