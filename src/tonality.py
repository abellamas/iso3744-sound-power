"""Tonality per ECMA-418-1 (TNR and PR from a narrow-band FFT) and running ACF (Ando) of the loudest microphone of each tool.
Run: python tonality.py  -> prints the tables and writes output/figures/narrowband_*.png. The assert checks a 1 kHz tone in pink noise."""
import sys
from pathlib import Path
import numpy as np
from scipy.signal import welch, find_peaks, bilinear_zpk, sosfilt, zpk2sos
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, NullFormatter

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import FIG, TOOLS as CFG_TOOLS
from spectrum import read_trimmed
from tool_sheet import calib_k
from config import MEDIA

plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman'], 'mathtext.fontset': 'stix', 'font.size': 9})
TOOLS = [(t["prefix"], t["label"], t["tonmic"]) for t in CFG_TOOLS]
DF = 0.25          # Hz, 0.25 % of 100 Hz (ECMA-418-1 clause 7), so also valid for every tone >= 100 Hz
P0 = 20e-6


def dbp(p):        # power (Pa^2) -> dB re 20 uPa
    return 10 * np.log10(np.maximum(p, 1e-30) / P0 ** 2)


def crit_edges(f):   # Formulas (2)-(8)
    d = 25 + 75 * (1 + 1.4 * (f / 1000) ** 2) ** 0.69
    if f <= 500:
        return f - d / 2, f + d / 2, d
    f1 = -d / 2 + np.sqrt(d ** 2 / 4 + f ** 2)
    return f1, f1 + d, d


def psd(takes, fs, df=DF):
    """Mean power in each FFT line [Pa^2], Hann window, linear (power) averaging over segments (50 %) and takes."""
    ps = [welch(x, fs, window='hann', nperseg=int(fs / df), noverlap=int(fs / df / 2), scaling='density')[1] for x in takes]
    f = np.arange(len(ps[0])) * df
    return f, np.mean(ps, axis=0) * df


def band(f, p, lo, hi):   # lines with lo <= f < hi
    m = (f >= lo) & (f < hi)
    return p[m].sum(), m.sum()


def tone_metrics(f, p, f0):
    """TNR (clause 11) and PR (clause 12) of the tone near f0. Returns dict. Single-tone case (11.6 not applied)."""
    df = f[1] - f[0]
    L = dbp(p)
    i0 = np.argmax(np.where(abs(f - f0) < 0.01 * f0, p, 0))
    ft = f[i0]
    f1, f2, dfc = crit_edges(ft)
    # tone band (11.2): lowest line on each side within 15 % of the critical band (7.5 % per side); if it sits on that edge, go on to the next local minimum
    hw = max(2, int(round(0.075 * dfc / df)))
    def edge(sign):
        k = i0 + sign * (1 + int(np.argmin(L[i0 + sign * np.arange(1, hw + 1)])))
        while abs(k - i0) >= hw and L[k + sign] < L[k]:
            k += sign
        return k
    kl, kr = edge(-1), edge(1)
    n = kr - kl + 1
    ptb = p[kl:kr + 1].sum()
    pt = ptb - (p[kl] + p[kr]) * n / 2                        # Formula (9)
    lt = dbp(max(pt, 1e-30))
    ptot, ntot = band(f, p, f1, f2)
    ln = dbp(ptot - pt) + 10 * np.log10(dfc / (ntot * df))     # Formula (10)
    # prominence ratio (clause 12)
    f1m, f2m = f1, f2
    if ft <= 171.4: f1l = 20.0
    elif ft <= 1600: f1l = -149.5 + 1.001 * ft - 6.90e-5 * ft ** 2
    else: f1l = 6.8 + 0.806 * ft - 8.20e-6 * ft ** 2
    f2u = (149.5 + 1.035 * ft + 7.70e-5 * ft ** 2) if ft <= 1600 else (3.3 + 1.215 * ft + 2.16e-5 * ft ** 2)
    pm, _ = band(f, p, f1m, f2m)
    pl, _ = band(f, p, f1l, f1m)
    pu, _ = band(f, p, f2m, f2u)
    wl = (f1m - f1l)
    pr = 10 * np.log10(pm) - 10 * np.log10(((100 / wl if ft <= 171.4 else 1) * pl + pu) * 0.5)   # Formulas (23), (24)
    return dict(exc=L[i0] - np.median(L[(f >= f1) & (f < f2)]), ft=ft, lt=lt, ln=ln, tnr=lt - ln, pr=pr, tb=n * df, tbmax=0.15 * dfc, dfc=dfc)


def criteria(ft):   # Formulas (12), (13), (25), (26)
    if ft < 1000:
        return 8.0 + 8.33 * np.log10(1000 / ft), 9.0 + 10 * np.log10(1000 / ft)
    return 8.0, 9.0


def candidates(f, p, excess=6.0, fmin=89.1, fmax=11200.0, maxn=8):
    """Spikes of the narrow-band spectrum, i.e. lines that exceed by >= `excess` dB the median level of the critical band around them."""
    L = dbp(p)
    # smooth over 1 Hz-ish so that noise bins do not count as peaks, then local maxima
    pk, _ = find_peaks(L)
    out = []
    for k in pk:
        if not fmin <= f[k] <= fmax: continue
        f1, f2, _ = crit_edges(f[k])
        m = (f >= f1) & (f < f2)
        if L[k] - np.median(L[m]) >= excess:
            out.append(k)
    out = sorted(out, key=lambda k: -L[k])
    keep = []                                        # one candidate per critical band (strongest), harmonics stay separate
    for k in out:
        if all(abs(f[k] - f[j]) > crit_edges(f[j])[2] / 2 for j in keep): keep.append(k)
    return sorted(f[k] for k in keep[:maxn])


def analyse_tool(prefix, mic, df=DF):
    K = calib_k()[mic - 1]
    takes, fs = [], None
    for t in (1, 2, 3):
        x, fs = read_trimmed(MEDIA / f"{prefix}_toma_{t}_mic_{mic}.wav")
        takes.append(x * 10 ** (K / 20) * P0)             # Pa
    f, p = psd(takes, fs, df)
    res = [tone_metrics(f, p, f0) for f0 in candidates(f, p)]
    for r in res:
        r['tnr_c'], r['pr_c'] = criteria(r['ft'])
        r['prom'] = r['tnr'] >= r['tnr_c'] or r['pr'] >= r['pr_c']
    return f, p, res


def a_weight(x, fs):   # IEC 61672 A-weighting as a digital filter (bilinear transform), ear filter of the ACF model
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
    p = -2 * np.pi * np.array([f1, f1, f4, f4, f2, f3])
    z, pd, k = bilinear_zpk([0, 0, 0, 0], p, (2 * np.pi * f4) ** 2 * 10 ** (1.9997 / 20), fs)
    return sosfilt(zpk2sos(z, pd, k), x)


def acf_running(x, fs, win=0.5, step=0.1, tmin=0.5e-3, tmax=20e-3):
    """Running normalised ACF of the A-weighted signal, integration window `win` s every `step` s.
    Returns (tau1 [s], phi1) per window, with tau1 = lag of the highest ACF peak in [tmin, tmax] (the first peak after tmin is
    only a ripple of the broadband spectrum here)."""
    x = a_weight(x, fs)
    n, hop, lag, k0 = int(win * fs), int(step * fs), int(tmax * fs), int(tmin * fs)
    out = []
    for s in range(0, len(x) - n + 1, hop):
        seg = x[s:s + n] - x[s:s + n].mean()
        a = np.fft.irfft(abs(np.fft.rfft(seg, 2 * n)) ** 2)[:lag]
        a = a / a[0]
        pk, _ = find_peaks(a[k0:])
        if len(pk):
            j = pk[np.argmax(a[k0:][pk])] + k0
            out.append((j / fs, a[j]))
    return np.array(out)


def check():
    fs = 48000
    rng = np.random.default_rng(0)
    w = rng.standard_normal(20 * fs)
    X = np.fft.rfft(w); fr = np.fft.rfftfreq(len(w), 1 / fs); X[1:] /= np.sqrt(fr[1:])   # pink
    pink = np.fft.irfft(X); pink *= 0.1 / pink.std()
    tone = pink + 0.05 * np.sqrt(2) * np.sin(2 * np.pi * 1000.0 * np.arange(len(w)) / fs)
    f, p = psd([tone], fs)
    r = tone_metrics(f, p, 1000.0)
    assert r['tnr'] > 8 and r['pr'] > 9 and abs(r['ft'] - 1000) < 1, r
    f, p = psd([pink], fs)
    assert tone_metrics(f, p, 1000.0)['tnr'] < 8     # no tone, no prominence
    t = np.arange(fs) / fs
    a = acf_running(np.sin(2 * np.pi * 500 * t) + 0.3 * pink[:fs] / pink.std(), fs)
    assert abs(np.median(a[:, 0]) - 2e-3) < 1e-4 and np.median(a[:, 1]) > 0.5
    ff = np.arange(0, 24000, 0.25)   # smoothing of a flat spectrum stays flat
    assert np.allclose(smooth_psy(ff, np.full(ff.size, 1e-6), np.geomspace(63, 16000, 50)), dbp(1e-6))
    print("tonality check OK")


def smooth_psy(f, p, fc):
    """Display-only smoothing like REW 'psychoacoustic': power mean over 1/3 oct below 100 Hz, 1/6 oct above 1 kHz,
    fraction log-interpolated in between. p = power per bin. Not used for TNR/PR."""
    def box(x, at):   # mean power over half the fraction around each 'at' (two passes = triangular window of width b)
        b = np.interp(np.log10(np.maximum(at, 1)), [2, 3], [1 / 3, 1 / 6]) / 2
        c = np.concatenate(([0], np.cumsum(x)))
        lo = np.searchsorted(f, at * 2 ** (-b / 2)); hi = np.searchsorted(f, at * 2 ** (b / 2), side='right')
        return (c[hi] - c[lo]) / np.maximum(hi - lo, 1)
    return dbp(box(box(p, f), fc))   # mean power per bin, same scale as the raw curve


def plot_narrowband(f, p, res, label, out):   # half-column panel, prominent tones marked in orange
    L = dbp(p)
    fig, ax = plt.subplots(figsize=(3.27, 2.6))
    m = (f >= 63) & (f <= 16000)
    ax.plot(f[m], L[m], color='#8fa8d8', lw=0.3, label='Narrowband (0.25 Hz)')
    fc = np.geomspace(63, 16000, 500)
    ax.plot(fc, smooth_psy(f, p, fc), color='navy', lw=1.0, label='Psychoacoustic smoothing')
    ax.legend(fontsize=7, loc='lower left', frameon=False, handlelength=1.5)
    for r in res:
        if r['prom']:
            y = L[np.argmin(abs(f - r['ft']))]
            ax.plot(r['ft'], y, 'o', color='tab:orange', ms=4, zorder=3)
            ax.annotate(f"{r['ft']:.0f} Hz", (r['ft'], y), (-4 if r['ft'] > 4000 else 4, 3), textcoords='offset points', fontsize=9, ha='right' if r['ft'] > 4000 else 'left')
    oct_ = [63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
    ax.set_xscale('log')
    ax.set_xticks(oct_, ['63', '125', '250', '500', '1k', '2k', '4k', '8k', '16k'], rotation=45, ha='right', rotation_mode='anchor')
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.set(xlim=(63, 16000), ylim=(-10, 60), xlabel='Frequency [Hz]', ylabel='$L_{Zeq}$ [dB]')
    ax.set_yticks(range(-10, 61, 10))
    ax.grid(color='0.85', lw=0.3)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    plt.close(fig)


if __name__ == '__main__':
    check()
    for (pre, name, mic), tag in zip(TOOLS, [t["tag"] for t in CFG_TOOLS]):
        f, p, res = analyse_tool(pre, mic)
        plot_narrowband(f, p, res, name, FIG / f"narrowband_{tag}.png")
        print(f"{name} (M{mic})  total {dbp(p.sum()):.1f} dB SPL, resolution {f[1]:.2f} Hz")
        top = sorted(res, key=lambda r: -r['exc'])[:3]      # the three most salient spikes of each tool
        for r in sorted(top, key=lambda r: r['ft']):
            print(f"  ft={r['ft']:8.2f} exc={r['exc']:.1f} Lt={r['lt']:.1f} Ln={r['ln']:.1f} TNR={r['tnr']:.1f} (>= {r['tnr_c']:.1f}) PR={r['pr']:.1f} (>= {r['pr_c']:.1f}) tone band {r['tb']:.1f} Hz (<= {r['tbmax']:.1f}) prominent={r['prom']}")
        x, fs = read_trimmed(MEDIA / f"{pre}_toma_1_mic_{mic}.wav")
        a = acf_running(x, fs)
        t1, ph = np.median(a[:, 0]), np.median(a[:, 1])
        print(f"  ACF  tau1 = {t1 * 1e3:.2f} ms  1/tau1 = {1 / t1:.1f} Hz  phi1 = {ph:.2f}  (windows {len(a)})")
        print("  ft*tau1 of prominent tones =", [(round(r['ft'], 1), round(r['ft'] * t1, 2)) for r in res if r['prom']])
