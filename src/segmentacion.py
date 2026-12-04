"""Segmentación de la superficie de medición (hemisferio + cilindro) por micrófono: vista superior (Lambert) y 3D."""
import os, time
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from mpl_toolkits.mplot3d import proj3d

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "STIXGeneral"],
                     "mathtext.fontset": "stix", "font.size": 9, "text.usetex": False})
from config import FIG
OUT = str(FIG)
W = 3.27
# azimut del usuario: 0 adelante (arriba), antihorario visto desde arriba
MICS = {1: (45, 0), 2: (315, 0), 3: (225, 0), 4: (135, 0), 5: (90, 45), 6: (0, 45), 7: (270, 45), 8: (180, 45), 9: (0, 90)}
COL = {1: "#a6cee3", 2: "#fdbf6f", 3: "#b2df8a", 4: "#fb9a99", 5: "#cab2d6", 6: "#ffff99", 7: "#8dd3c7", 8: "#fccde5", 9: "#d9d9d9"}
# región: (az0, az1, elev0, elev1, con_cilindro)
REG = {k: (a-45, a+45, 0, 22.5, True) if e == 0 else (a-45, a+45, 22.5, 67.5, False) for k, (a, e) in MICS.items() if k < 9}
REG[9] = (0, 360, 67.5, 90, False)

# ---- áreas analíticas ----
s = lambda d: np.sin(np.radians(d))
A = {k: np.pi/2 + 2*np.pi*s(22.5)/4 if k <= 4 else 2*np.pi*(s(67.5)-s(22.5))/4 if k <= 8 else 2*np.pi*(1-s(67.5)) for k in MICS}
assert abs(sum(A.values()) - 4*np.pi) < 1e-9
print("Mic   Area [m2]   [%]")
for k, a in A.items(): print(f"M{k}    {a:8.4f}   {100*a/(4*np.pi):5.1f}")
print(f"Total {sum(A.values()):8.4f}   (4*pi = {4*np.pi:.4f})")

def save(fig, name):
    for _ in range(5):  # ponytail: el sync a veces bloquea el archivo; reintento
        try: fig.savefig(f"{OUT}/{name}", dpi=300, facecolor="w", bbox_inches="tight", pad_inches=0.03); break
        except OSError: time.sleep(1)
    else: raise OSError(name)
    plt.close(fig)

# ---------- Figura 1: superior (Lambert azimutal de áreas iguales) ----------
rho = lambda elev: 2*s((90-np.asarray(elev))/2)          # hemisferio: elev 0 -> sqrt2, 90 -> 0
rho_cyl = lambda d: np.sqrt(2+2*np.asarray(d))           # cilindro: profundidad 0..1 -> sqrt2..2
xy = lambda az, r: (-r*s(az), r*np.cos(np.radians(az)))  # 0 arriba, 90 izquierda
fig, ax = plt.subplots(figsize=(W, 3.2))
for k, (a0, a1, e0, e1, cyl) in REG.items():
    az = np.linspace(a0, a1, 60)
    r_in, r_out = rho(e1), rho(e0) if not cyl else rho_cyl(1)
    poly = np.array(xy(az, r_out)).T if k == 9 else np.vstack([np.array(xy(az, r_out)).T, np.array(xy(az[::-1], r_in)).T])
    ax.add_patch(Polygon(poly, fc=COL[k], ec="k", lw=0.5))
    am, e = MICS[k]
    ax.plot(*xy(am, rho(e)), "ko", ms=2.5, zorder=5)
    ax.text(*(xy(am, 1.72) if k < 5 else (0, -0.2) if k == 9 else (xy(am, rho(e))[0], -0.2) if k in (5, 7) else xy(am, rho(e)+0.2)), f"M{k}", ha="center", va="center", fontsize=9)
t = np.linspace(0, 360, 400)
ax.plot(*xy(t, np.sqrt(2)), "k:", lw=0.9)
ax.text(*xy(25, 1.7), "cylinder", fontsize=7, style="italic", ha="center", va="center")
for e in (22.5, 67.5): ax.plot(*xy(t, rho(e)), color="0.4", ls="--", lw=0.5)
for a, txt in ((0, "Chuck (0°)"), (90, "90°"), (180, "180°"), (270, "270°")):
    x, y = xy(a, 2.0)
    ax.text(x*1.0 + (-0.1 if a == 90 else 0.1 if a == 270 else 0), y + (0.12 if a == 0 else -0.12 if a == 180 else 0), txt,
            ha="right" if a == 90 else "left" if a == 270 else "center", va="bottom" if a == 0 else "top" if a == 180 else "center", fontsize=8)
ax.set(xlim=(-2.45, 2.45), ylim=(-2.4, 2.4)); ax.set_aspect("equal"); ax.set_axis_off()
ax.text(0, -2.38, "Lambert equal-area projection", ha="center", va="top", fontsize=7)
ax.set_ylim(-2.6, 2.4)
save(fig, "segmentacion_superior.png")

# ---------- Figura 2: 3D en proyección ortográfica, convención de dibujo técnico ----------
# x = -cos(el)·sin(az), y = cos(el)·cos(az), z = sen(el); 0° = +y; cilindro: z de 0 a -1
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
rad = np.radians
p3 = lambda az, el: np.array(np.broadcast_arrays(-np.cos(rad(el))*s(az), np.cos(rad(el))*np.cos(rad(az)), s(el)))
EL, AZ = 22, 145  # setup_3d: elev 22, azim -35 con 0° = -y; aquí 0° = +y, giro de 180°
cam = np.array([np.cos(rad(EL))*np.cos(rad(AZ)), np.cos(rad(EL))*np.sin(rad(AZ)), s(EL)])
fig = plt.figure(figsize=(W, 3.2)); ax = fig.add_subplot(projection="3d"); ax.set_proj_type("ortho")
LS = dict(vis=dict(color="k", lw=0.7, ls="-", zorder=500), hid=dict(color="0.45", lw=0.5, ls=(0, (4, 2)), zorder=400))
SIL = dict(color="k", lw=1.2, zorder=600)
def curve(P, N):
    """P: (n,3) puntos, N: normales (n,3). Parte la curva en tramos visibles (continua) y ocultos (discontinua)."""
    vis = (N @ cam) > 1e-9
    i = 0
    while i < len(P) - 1:
        j = i
        while j < len(P) - 1 and vis[j] == vis[i]: j += 1
        seg = P[i:j+1]; ax.plot(*seg.T, **LS["vis" if vis[i] else "hid"]); i = j
# caras visibles rellenas (opacas); las traseras no se rellenan
polys, cols = [], []
def quads(F, nrm, c, n1, n2):
    X, Y, Z = F
    for i in range(n1):
        for j in range(n2):
            q = np.array([[X[i, j], Y[i, j], Z[i, j]], [X[i+1, j], Y[i+1, j], Z[i+1, j]],
                          [X[i+1, j+1], Y[i+1, j+1], Z[i+1, j+1]], [X[i, j+1], Y[i, j+1], Z[i, j+1]]])
            if nrm(q.mean(0)) @ cam > 0: polys.append(q); cols.append(c)
for k, (a0, a1, e0, e1, cyl) in REG.items():
    az, el = np.meshgrid(np.linspace(a0, a1, 25), np.linspace(e0, e1, 9), indexing="ij")
    quads(p3(az, el), lambda p: p, COL[k], 24, 8)
    if cyl:
        az, z = np.meshgrid(np.linspace(a0, a1, 25), np.linspace(-1, 0, 5), indexing="ij")
        quads((-s(az), np.cos(rad(az)), z), lambda p: np.array([p[0], p[1], 0]), COL[k], 24, 4)
ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors=cols, linewidths=0.3, zorder=1))
# aristas
t = np.linspace(0, 360, 361)
for e in (22.5, 67.5):                                     # círculos de elevación (normal = posición)
    P = p3(t, e).T; curve(P, P)
P = p3(t, 0).T; curve(P, np.c_[P[:, :2], 0*t])             # borde hemisferio/cilindro
P = np.c_[-s(t), np.cos(rad(t)), -np.ones_like(t)]; curve(P, np.c_[P[:, :2], 0*t])  # base del cilindro
for a in (0, 90, 180, 270):                                # meridianos de M1-M4: hemisferio 0-22,5 y generatriz
    P = p3(np.full(20, a), np.linspace(0, 22.5, 20)).T; curve(P, P)
    g = np.array([-s(a), np.cos(rad(a))]); P = np.array([[*g, 0.0], [*g, -1.0]]); curve(P, np.c_[P[:, :2], [0, 0]])
for a in (45, 135, 225, 315):                              # meridianos de M5-M8
    P = p3(np.full(30, a), np.linspace(22.5, 67.5, 30)).T; curve(P, P)
# silueta: arco máximo del hemisferio perpendicular a la cámara y dos generatrices del cilindro
u = np.array([-np.sin(rad(AZ)), np.cos(rad(AZ)), 0]); w = np.cross(cam, u); w *= np.sign(w[2])
th = np.linspace(0, np.pi, 100); ax.plot(*(np.cos(th)[:, None]*u + np.sin(th)[:, None]*w).T, **SIL)
for sg in (1, -1): ax.plot(*np.array([sg*u, sg*u - [0, 0, 1]]).T, **SIL)
ax.plot(*np.array([-u - [0, 0, 1], -u - [0, 0, 1]]).T, **SIL)
# piso, ejes de simetría (raya-punto) y herramienta
ax.plot(1.15*np.cos(rad(t)), 1.15*np.sin(rad(t)), -np.ones_like(t), color="0.75", lw=0.5, zorder=1)
CL = dict(color="k", lw=0.5, ls=(0, (8, 2, 1, 2)), zorder=450)
ax.plot([0, 0], [0, 1.45], [0, 0], **CL); ax.plot([0, 0], [0, 0], [-1, 1.2], **CL)
ax.set(xlim=(-1.3, 1.3), ylim=(-1.3, 1.3), zlim=(-1.3, 1.3)); ax.set_box_aspect((1, 1, 1), zoom=1.5)
ax.view_init(elev=EL, azim=AZ); ax.set_axis_off(); fig.subplots_adjust(0, 0, 1, 1)
P2 = lambda q: proj3d.proj_transform(*q, ax.get_proj())[:2]
ax.annotate("×", P2((0, 0, 0)), ha="center", va="center", fontsize=10, zorder=1000)
ax.annotate("Chuck (0°)", P2((0, 1.45, 0)), xytext=(3, -9), textcoords="offset points", ha="left", fontsize=8, zorder=1000)
OFF = {1: (12, 4), 2: (-10, 6), 4: (11, 7), 9: (14, 6), 7: (-8, 5)}
for k, (a, e) in MICS.items():
    q = p3(a, e); v = q @ cam > -1e-6  # en la silueta cuenta como visible
    ax.plot(*[[c] for c in q], "o", ms=3, mfc="k" if v else "w", mec="k" if v else "0.45", mew=0.6, zorder=900)
    ax.annotate(f"M{k}", P2(q*1.0), xytext=OFF.get(k, (0, 7)), textcoords="offset points", ha="center", va="center", fontsize=8,
                color="k" if v else "0.45", zorder=1000)
save(fig, "segmentacion_3d.png")
