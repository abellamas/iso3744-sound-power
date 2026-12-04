"""Directivity maps of dL_W,i = L_WA,i - L_WA (global): each mic owns its surface segment (same segmentation as segmentacion.py); the piecewise-constant field is blurred with a small Gaussian over the surface so segment cores keep their value and only the borders blend."""
import os, sys, time, zlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import TOOLS as CFG_TOOLS
import plot_boxplot as pb          # reuse: per-mic L_WA (pb.data, 3 takes x 9 mics) and global L_WA (pb.lpa, asserted there)
from segmentacion import MICS, REG, rho, rho_cyl, xy, p3, s, COL      # (azimuth ccw from top, 0 = chuck; elevation) in degrees

OUT = pb.OUT.parent
TAGS = [t["tag"] for t in CFG_TOOLS]
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'STIXGeneral'], 'mathtext.fontset': 'stix', 'font.size': 9})

import matplotlib.patches as mp
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from mpl_toolkits.mplot3d import proj3d
unit = lambda az, el: np.array(np.broadcast_arrays(-np.cos(np.radians(el)) * np.sin(np.radians(az)), np.cos(np.radians(el)) * np.cos(np.radians(az)), np.sin(np.radians(el))))
V = np.array([unit(*MICS[k]) for k in range(1, 10)])                       # (9, 3)

# dL_i per tool: energetic mean of the 3 takes per mic
dL = []
for d, g in zip(pb.data, pb.lpa):
    lw = 10 * np.log10(np.mean(10 ** (np.array(d).reshape(3, 9) / 10), axis=0))
    dL.append(lw - g)
dL = np.array(dL)
for t, r in zip(TAGS, dL): print(t, np.round(r, 2))
print("min", dL.min().round(2), "max", dL.max().round(2))
assert np.all(np.abs(dL) < 2.5) and np.allclose(pb.lpa, [t["expect"][1] for t in CFG_TOOLS], atol=0.05)
LIM = 2.0 if np.abs(dL).max() <= 2 else 2.5
norm, cmap = Normalize(-LIM, LIM), plt.get_cmap('YlOrRd')   # sequential single hue: quieter = light yellow, louder = deep red (norm reset per tool below)

def save(fig, name):
    for _ in range(8):  # ponytail: File sync sometimes locks the file (EINVAL); retry
        try: fig.savefig(OUT / name, dpi=300, facecolor='w'); break
        except OSError: import time; time.sleep(1)
    else: raise OSError(name)
    plt.close(fig)

def cbar(fig, ax, g):
    """Vertical colorbar inside the figure, absolute L_WA,i [dB(A)], range = this tool's own min..max (current norm)."""
    ax.set_position([0, 0, 0.78, 1])
    cax = fig.add_axes([0.79, 0.14, 0.03, 0.72]); cax.tick_params(labelsize=8)
    lo, hi = norm.vmin + g, norm.vmax + g
    fig.colorbar(plt.cm.ScalarMappable(Normalize(lo, hi), cmap), cax=cax,
                 ticks=np.arange(np.ceil(lo * 2) / 2, hi + 0.01, 0.5), label=r"$L_{WA,i}$ [dB(A)]")

rad = np.radians
SIG = 0.18   # Gaussian width as chord on the R = 1 m surface (~10 deg): blends ~20 deg around each border, segment cores (>= 22.5 deg wide) keep their value

def seg_of(P):
    """Mic index (1..9) owning each surface point P (n, 3): cylinder z < 0 belongs to the lower ring."""
    az = np.degrees(np.arctan2(-P[:, 0], P[:, 1])) % 360
    el = np.degrees(np.arcsin(np.clip(P[:, 2], 0, 1)))
    low = np.array([1, 4, 3, 2])[(az // 90).astype(int) % 4]
    mid = np.array([6, 5, 8, 7])[(((az + 45) % 360) // 90).astype(int) % 4]
    return np.where(el >= 67.5, 9, np.where(el >= 22.5, mid, low))

# area-weighted source samples of the whole measurement surface (hemisphere + cylinder), step 2 deg
_a, _e = np.meshgrid(np.arange(1, 360, 2.0), np.arange(1, 90, 2.0), indexing='ij')
_az, _z = np.meshgrid(np.arange(1, 360, 2.0), np.arange(-0.99, 0, 0.02 * 1.75), indexing='ij')
SRC = np.vstack([p3(_a.ravel(), _e.ravel()).T, np.c_[-s(_az.ravel()), np.cos(rad(_az.ravel())), _z.ravel()]])
AREA = np.r_[np.cos(rad(_e.ravel())) * rad(2) ** 2, np.full(_az.size, rad(2) * 0.035)]
SEG = seg_of(SRC)

ONEHOT = ((SEG[:, None] == np.arange(1, 10)) * AREA[:, None]).astype(np.float32)   # (M, 9) area of each source sample per mic
S2 = (SRC ** 2).sum(1).astype(np.float32)

def weights(P):
    """(n, 9) share of each mic's segment in the Gaussian blur at P. Geometry only, so it is the same for every tool."""
    key = AQUI / f".dir_w_{SIG}_{len(P)}_{zlib.crc32(np.round(P, 6).tobytes()):x}.npy"   # ponytail: disk cache, rerun is instant
    if key.exists(): return np.load(key)
    P32 = P.astype(np.float32); W = np.empty((len(P), 9), np.float32)
    for i in range(0, len(P), 4000):
        p = P32[i:i + 4000]
        d2 = (p ** 2).sum(1)[:, None] + S2[None] - 2 * p @ SRC.T.astype(np.float32)
        W[i:i + 4000] = np.exp(-d2 / (2 * SIG ** 2)) @ ONEHOT
    W /= W.sum(1, keepdims=True); np.save(key, W); return W

def field(P, dl):
    """Gaussian-blurred dL at surface points P (n, 3), energetic average."""
    return 10 * np.log10(weights(P) @ 10 ** (dl / 10))

# check: segment cores keep their value, blur stays within the measured range
_t = np.array([0.5, -1.5, 1.0, 0.0, 0.3, -0.8, 0.9, -0.2, 1.2])
_f = field(V, _t); assert np.all(np.abs(_f - _t) < 0.3) and _f.min() >= _t.min() - 1e-9 and _f.max() <= _t.max() + 1e-9, _f - _t
txtc = lambda v: 'w' if np.dot(cmap(norm(v))[:3], (0.299, 0.587, 0.114)) < 0.5 else 'k'   # text colour by background luminance
lab = lambda k, v: f"M{k}\n{G + v:.1f}"                                  # absolute L_WA,i [dB(A)]
EL3, AZ3 = 22, 145                                                          # same camera as segmentacion_3d
cam = np.array([np.cos(rad(EL3)) * np.cos(rad(AZ3)), np.cos(rad(EL3)) * np.sin(rad(AZ3)), np.sin(rad(EL3))])
for tag, dl, G in zip(TAGS, dL, pb.lpa):
    if os.environ.get("ONLY", tag) != tag: continue          # ONLY=skil2211 regenerates one tool
    norm = Normalize(np.floor((G + dl.min()) * 2) / 2 - G, np.ceil((G + dl.max()) * 2) / 2 - G)   # one scale per tool: its own min..max rounded to 0.5 dB
    col = {k: cmap(norm(dl[k - 1])) for k in MICS}
    # top view (same sectors/rings as segmentacion_superior.png, hemisphere + cylinder)
    fig, ax = plt.subplots(figsize=(3.27, 2.9))
    g = np.linspace(-2, 2, 241); X, Y = np.meshgrid(g, g); R = np.hypot(X, Y); A = np.degrees(np.arctan2(-X, Y))
    inside = R <= 2
    Ez = np.where(R <= np.sqrt(2), 90 - 2 * np.degrees(np.arcsin(np.clip(R / 2, 0, 1))), 0)
    Zc = np.where(R > np.sqrt(2), -(R ** 2 - 2) / 2, 0)
    P = np.c_[(-np.cos(rad(Ez)) * s(A))[inside], (np.cos(rad(Ez)) * np.cos(rad(A)))[inside], np.where(Zc < 0, Zc, s(Ez))[inside]]
    img = np.full(X.shape, np.nan); img[inside] = field(P, dl)
    im = ax.imshow(img, extent=(-2, 2, -2, 2), origin='lower', cmap=cmap, norm=norm, interpolation='bilinear')
    im.set_clip_path(mp.Circle((0, 0), 2, transform=ax.transData))
    for k, (a0, a1, e0, e1, cyl) in REG.items():
        az = np.linspace(a0, a1, 60); r_in, r_out = rho(e1), rho_cyl(1) if cyl else rho(e0)
        poly = np.array(xy(az, r_out)).T if k == 9 else np.vstack([np.array(xy(az, r_out)).T, np.array(xy(az[::-1], r_in)).T])
        ax.add_patch(mp.Polygon(poly, fc='none', ec='k', lw=0.4))
        x, y = xy(MICS[k][0], 1.72 if k < 5 else rho(MICS[k][1])) if k < 9 else (0, 0)
        ax.text(x, y, lab(k, dl[k - 1]), ha='center', va='center', fontsize=8, color=txtc(dl[k - 1]), linespacing=1.0)
    t = np.linspace(0, 360, 400)
    ax.plot(*xy(t, np.sqrt(2)), 'k:', lw=0.6)
    for a_, txt in ((0, "Chuck (0°)"), (90, "90°"), (180, "180°"), (270, "270°")):
        x, y = xy(a_, 2.0)
        ax.text(x + (-0.1 if a_ == 90 else 0.1 if a_ == 270 else 0), y + (0.1 if a_ == 0 else -0.1 if a_ == 180 else 0), txt,
                ha='right' if a_ == 90 else 'left' if a_ == 270 else 'center', va='bottom' if a_ == 0 else 'top' if a_ == 180 else 'center', fontsize=8)
    ax.set(xlim=(-2.75, 2.75), ylim=(-2.5, 2.5)); ax.set_aspect('equal'); ax.set_axis_off()
    fig.subplots_adjust(0, 0, 1, 1); cbar(fig, ax, G); save(fig, f"directivity_top_{tag}.png")
    # 3D
    polys, cols = [], []
    def quads(F, nrm, c, n1, n2):
        X, Y, Z = F
        for i in range(n1):
            for j in range(n2):
                q = np.array([[X[i, j], Y[i, j], Z[i, j]], [X[i+1, j], Y[i+1, j], Z[i+1, j]], [X[i+1, j+1], Y[i+1, j+1], Z[i+1, j+1]], [X[i, j+1], Y[i, j+1], Z[i, j+1]]])
                if nrm(q.mean(0)) @ cam > 0: polys.append(q); cols.append(q.mean(0))
    for k, (a0, a1, e0, e1, cyl) in REG.items():
        az, el = np.meshgrid(np.linspace(a0, a1, 46), np.linspace(e0, e1, 13 if k == 9 else 10 if k < 5 else 19), indexing='ij')
        quads(p3(az, el), lambda p: p, None, az.shape[0] - 1, az.shape[1] - 1)
        if cyl:
            az, z = np.meshgrid(np.linspace(a0, a1, 46), np.linspace(-1, 0, 21), indexing='ij')
            quads((-s(az), np.cos(rad(az)), z), lambda p: np.array([p[0], p[1], 0]), None, 45, 20)
    C = np.array(cols); C[:, 2] = np.where(C[:, 2] > 0, C[:, 2], -1e-3)           # quad centres sit just inside the surface
    C = C / np.where(C[:, 2:] > 0, np.linalg.norm(C, axis=1, keepdims=True), np.linalg.norm(C[:, :2], axis=1, keepdims=True))
    C[:, 2] = np.array(cols)[:, 2]; cols = cmap(norm(field(C, dl)))
    fig = plt.figure(figsize=(3.27, 2.9)); ax = fig.add_subplot(projection='3d'); ax.set_proj_type('ortho')
    ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors=cols, linewidths=0.2))
    def curve(P, N):                                                        # visible parts only, thin black
        v = (N @ cam) > 1e-9; P = np.where(v[:, None], P, np.nan); ax.plot(*P.T, color='k', lw=0.4, zorder=500)
    t = np.linspace(0, 360, 361)
    for e in (22.5, 67.5): P = p3(t, e).T; curve(P, P)
    P = p3(t, 0).T; curve(P, np.c_[P[:, :2], 0 * t])
    P = np.c_[-s(t), np.cos(rad(t)), -np.ones_like(t)]; curve(P, np.c_[P[:, :2], 0 * t])
    for a_ in (0, 90, 180, 270):
        P = p3(np.full(20, a_), np.linspace(0, 22.5, 20)).T; curve(P, P)
        g = np.array([-s(a_), np.cos(rad(a_))]); P = np.array([[*g, 0.0], [*g, -0.5], [*g, -1.0]]); curve(P, np.c_[P[:, :2], [0, 0, 0]])
    for a_ in (45, 135, 225, 315): P = p3(np.full(30, a_), np.linspace(22.5, 67.5, 30)).T; curve(P, P)
    u = np.array([-np.sin(rad(AZ3)), np.cos(rad(AZ3)), 0]); w_ = np.cross(cam, u); w_ *= np.sign(w_[2])
    th = np.linspace(0, np.pi, 100); ax.plot(*(np.cos(th)[:, None] * u + np.sin(th)[:, None] * w_).T, color='k', lw=0.8, zorder=600)
    for sg in (1, -1): ax.plot(*np.array([sg * u, sg * u - [0, 0, 1]]).T, color='k', lw=0.8, zorder=600)
    ax.set(xlim=(-1.3, 1.3), ylim=(-1.3, 1.3), zlim=(-1.3, 1.3)); ax.set_box_aspect((1, 1, 1), zoom=1.5)
    ax.view_init(elev=EL3, azim=AZ3); ax.set_axis_off(); fig.subplots_adjust(0, 0, 1, 1)
    P2 = lambda q: proj3d.proj_transform(*q, ax.get_proj())[:2]
    ax.annotate("", P2((0, 1.45, 0)), P2((0, 1.0, 0)), arrowprops=dict(arrowstyle='-|>', lw=1, color='k'))
    ax.annotate("Chuck (0°)", P2((0, 1.45, 0)), xytext=(3, -9), textcoords='offset points', ha='left', fontsize=8)
    for k in MICS:
        q = V[k - 1]
        if q @ cam > 0.05:                                                  # label only mics clearly on the visible side
            ax.annotate(lab(k, dl[k - 1]), P2(q * ([0.75, 0.75, 1] if k < 5 else 1) - ([0, 0, 0.4] if k < 5 else 0)), ha='center', va='center', fontsize=8, color=txtc(dl[k - 1]), linespacing=1.0, zorder=1000, annotation_clip=False)
    cbar(fig, ax, G); save(fig, f"directivity_3d_{tag}.png")
