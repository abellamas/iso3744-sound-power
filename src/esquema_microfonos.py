"""Setup figures (EN 60745): 3D, top and side views."""
import os, time
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import proj3d

from config import FIG
OUT = str(FIG)
R, H = 1.0, 1.0  # radio de la superficie y altura de la herramienta [m]
# (azimut, elevación) en grados; azimut 0 = -y, crece hacia +x
MICS = {1: (45, 0), 2: (315, 0), 3: (225, 0), 4: (135, 0), 5: (90, 45),
        6: (0, 45), 7: (270, 45), 8: (180, 45), 9: (0, 90)}
STD = {1, 2, 3, 4, 9}
C_STD, C_ADD = "tab:red", "tab:blue"

def pos(phi, th):
    p, t = np.radians(phi), np.radians(th)
    return R*np.cos(t)*np.sin(p), -R*np.cos(t)*np.cos(p), H + R*np.sin(t)

P = {k: np.array(pos(*v)) for k, v in MICS.items()}
# SLM: 0.08 m radially outward from M2 (horizontal)
u = P[2][:2] - [0, 0]; u = u/np.linalg.norm(u)
SLM = P[2] + np.array([*(0.08*u), 0])


BOX = dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75)
MS = 30  # scatter size mics

def lab(ax, q, text, off, **kw):
    """Etiqueta con offset en puntos y fondo blanco; q 2D o 3D (se proyecta)."""
    if len(q) == 3:
        x, y, _ = proj3d.proj_transform(*q, ax.get_proj()); q = (x, y)
    ax.annotate(text, q, xytext=off, textcoords="offset points", fontsize=9, bbox=BOX, zorder=10, **kw)

def mics(ax, proj, offs, dflt=(6, 5)):
    grp = {}  # proyecciones coincidentes (lateral): una etiqueta "M1/M2"
    for k, p in P.items():
        grp.setdefault(tuple(np.round(proj(p), 3)), []).append(k)
    for k, p in P.items():
        q = proj(p); c = C_STD if k in STD else C_ADD
        ax.scatter(*q, c=c, s=MS, zorder=5, **({"depthshade": False} if len(q) == 3 else {}))
        g = grp[tuple(np.round(q, 3))]
        if k == g[0]:
            t = "/".join(f"M{i}" for i in g); lab(ax, q, t, offs.get(t, dflt))

def slm(ax, q, text_off):
    kw = dict(depthshade=False) if len(q) == 3 else {}
    ax.scatter(*q, marker="s", s=28, facecolors="none", edgecolors="k", lw=1, zorder=6, **kw)
    lab(ax, q, "SLM", text_off)

def leyenda(ax, y=1):
    h = [plt.Line2D([], [], marker="o", ls="", c=C_STD, label="EN 60745 microphones (M1–M4, M9)"),
         plt.Line2D([], [], marker="o", ls="", c=C_ADD, label="Additional microphones (M5–M8)"),
         plt.Line2D([], [], marker="s", ls="", c="k", mfc="none", label="SLM (sound level meter)")]
    ax.legend(handles=h, loc="upper right", bbox_to_anchor=(1, y), fontsize=8, markerscale=0.7, handletextpad=0.2,
              labelspacing=0.25, borderpad=0.3, borderaxespad=0, frameon=False)

def save(fig, name):
    for _ in range(5):  # ponytail: el sync de Windows a veces bloquea el archivo (EINVAL); reintento
        try:
            fig.savefig(f"{OUT}/{name}", dpi=300, facecolor="w", bbox_inches="tight", pad_inches=0.25); break
        except OSError:
            time.sleep(1)
    else:
        raise OSError(name)
    plt.close(fig)
    trim(f"{OUT}/{name}")

def trim(path, pad=40):
    # ponytail: bbox_inches="tight" deja blanco en el eje 3D; recorto el PNG al contenido
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    x0, y0, x1, y1 = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    im.crop((max(x0-pad, 0), max(y0-pad, 0), min(x1+pad, im.width), min(y1+pad, im.height))).save(path, dpi=(300, 300))

# ---------- 3D ----------
fig = plt.figure(figsize=(4.2, 3.7)); ax = fig.add_subplot(projection="3d")
t = np.linspace(0, 2*np.pi, 200)
ax.plot(R*np.cos(t), R*np.sin(t), 0*t, c="gray", lw=0.6, alpha=0.5)  # base
th, ph = np.meshgrid(np.linspace(0, np.pi/2, 10), np.linspace(0, 2*np.pi, 25))
ax.plot_wireframe(R*np.cos(th)*np.cos(ph), R*np.cos(th)*np.sin(ph), H+R*np.sin(th), color="gray", alpha=0.35, lw=0.5)
z, ph = np.meshgrid(np.linspace(0, H, 5), np.linspace(0, 2*np.pi, 25))
ax.plot_wireframe(R*np.cos(ph), R*np.sin(ph), z, color="gray", alpha=0.35, lw=0.5)
ax.plot([0, 0], [0, 0], [0, H], "k-", lw=2)  # trípode
for a in (90, 210, 330):
    ax.plot([0, 0.3*np.cos(np.radians(a))], [0, 0.3*np.sin(np.radians(a))], [0, 0], "k-", lw=1.5)
ax.scatter(0, 0, H, c="k", s=60, depthshade=False)
ax.quiver(0, 0, H, 0, -0.4, 0, color="k", lw=2, arrow_length_ratio=0.3)
ax.set(xlim=(-1.1, 1.1), ylim=(-1.1, 1.1), zlim=(0, 2.1))
ax.set_box_aspect((2.2, 2.2, 2.1), zoom=1.0); ax.set_position([-0.2, -0.25, 1.4, 1.4]); ax.view_init(elev=22, azim=-35); ax.set_axis_off()
lab(ax, (0, -0.4, H), "Chuck (0°)", (-62, -16))
lab(ax, (0, 0, 0.5), "Tripod", (8, -4))
mics(ax, lambda p: tuple(p), {})
slm(ax, SLM, (-34, -4))
leyenda(fig, 1.0); save(fig, "setup_3d.png")

# ---------- superior ----------
fig, ax = plt.subplots(figsize=(7, 7))
ax.plot(R*np.cos(t), R*np.sin(t), "k:", lw=1)
ax.plot(0, 0, "ko", ms=10); ax.annotate("", (0, -0.4), (0, 0), arrowprops=dict(arrowstyle="-|>", lw=2))
lab(ax, (0, -0.25), "Chuck (0°)", (8, -4))
for a in (0, 90, 180, 270):
    x, y, _ = pos(a, 0); ax.text(1.14*x, 1.14*y, f"{a}°", ha="center", va="center", fontsize=10, color="gray")
mics(ax, lambda p: (p[0], p[1]), {"M1": (8, -16), "M4": (8, 6), "M2": (6, 6), "M3": (-20, 6), "M7": (-20, 6), "M9": (8, 6), "M6": (8, 4), "M8": (8, 4)})
slm(ax, SLM[:2], (-28, -14))
ax.set(xlim=(-1.35, 1.35), ylim=(-1.35, 1.35))
ax.set_aspect("equal"); ax.set_axis_off(); leyenda(fig); save(fig, "setup_superior.png")

# ---------- lateral (proyección ortográfica mirando a lo largo del eje M1-M3, azimut 45°) ----------
fig, ax = plt.subplots(figsize=(8, 8))
dirv = lambda a: np.array([np.sin(np.radians(a)), -np.cos(np.radians(a))])
uh = dirv(135)  # horizontal del dibujo: perpendicular al eje de vista (M4 a +u, M2 a -u)
pl = lambda p: (float(np.dot(p[:2], uh)), p[2])
a = np.linspace(0, np.pi, 100)
ax.plot(R*np.cos(a), H+R*np.sin(a), "gray", lw=1)
ax.plot([-R, -R, R, R], [H, 0, 0, H], "gray", lw=1)
ax.plot([-1.4, 1.4], [0, 0], "k", lw=1.5)
ax.plot([0, 0], [0, H], "k-", lw=2)
for g in (90, 210, 330): ax.plot([0, 0.3*np.dot([np.cos(np.radians(g)), np.sin(np.radians(g))], uh)], [H, 0], "k-", lw=1)
ax.plot(0, H, "ko", ms=7)
ch = 0.4*np.dot(dirv(0), uh)  # mandril (0° = -y) proyectado
ax.annotate("", (ch, H), (0, H), arrowprops=dict(arrowstyle="-|>", lw=2))
lab(ax, (ch/2, H), "Chuck (0°)", (-30, 8))
mics(ax, pl, {"M1/M3": (10, -4), "M2": (6, -16), "M4": (8, 5), "M5/M8": (-22, -18), "M6/M7": (-22, -18), "M9": (8, 4)})
slm(ax, pl(SLM), (-30, 8))
ax.annotate("", (-1.3, 0), (-1.3, H), arrowprops=dict(arrowstyle="<->")); lab(ax, (-1.3, 0.5), "1 m", (-30, -4))
ax.annotate("", (0, -0.2), (-R, -0.2), arrowprops=dict(arrowstyle="<->")); lab(ax, (-0.5, -0.2), "R = 1 m", (-24, 6))
ax.set(xlim=(-1.7, 1.5), ylim=(-0.45, 2.1))
ax.set_aspect("equal"); ax.set_axis_off(); leyenda(fig); save(fig, "setup_lateral.png")
assert abs(pl(P[2])[0] + 1) < 1e-9 and abs(pl(P[4])[0] - 1) < 1e-9 and abs(pl(P[1])[0]) < 1e-9 and abs(pl(P[3])[0]) < 1e-9

# chequeo: M6 en dirección del mandril (-y) y M9 arriba
assert np.allclose(P[6][:2], [0, -np.cos(np.pi/4)]) and np.allclose(P[9], [0, 0, 2]) and P[1][0] > 0 > P[1][1]
assert abs(np.linalg.norm(SLM - P[2]) - 0.08) < 1e-9
