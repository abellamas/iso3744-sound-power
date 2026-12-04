"""Rebuild sheet bg_noise in measures.xlsx (mics in rows, 1/3-octave bands in columns). Only measured dBFS are written
from Python, everything else is an Excel formula. Other sheets are kept (utils gets a row copy of the A-weighting)."""
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as col

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import MEDIA, XLSX as DEST
from utils import A_WEIGHTING
from spectrum import read_trimmed, leq_bands
from global_levels import overall

BOLD = Font(bold=True)
C0, C1 = 2, 32                    # bands in columns B..AF
OV = (33, 34, 35, 36)             # AG Z 50-10k, AH A 50-10k, AI Z 20-20k, AJ A 20-20k
FR = f"$B$2:$AF$2"
IN = f"({FR}>=50)*({FR}<=10000)"
FIRST, LAST = col(C0), col(C1)
W = "geometry!$F$2:$F$10"         # weights, column M1..M9
AROW = "utils!$B$35:$AF$35"       # A-weighting as a row (copy of utils!B2:B32)
BGS = (("INITIAL", "ruido_inicial"), ("FINAL", "ruido_final"))
SURF = "Surface average (ISO 3744 §8.2.2.2, area-weighted)"

# ---------- data: full 20 s takes, no trimming ----------
def band_levels(path):
    x, fs = sf.read(path)
    return leq_bands(x[:, 0] if x.ndim > 1 else x, fs)

dbfs, freqs = {}, None
for bg, name in BGS:
    for t in (1, 2, 3):
        cols = []
        for i in range(1, 10):
            freqs, L = band_levels(MEDIA / f"{name}_toma_{t}_mic_{i}.wav")
            cols.append(L)
        dbfs[bg, t] = np.array(cols)          # (9, 31)
assert len(freqs) == 31

# ---------- workbook ----------
wb = load_workbook(DEST)
if "bg_noise" in wb.sheetnames:
    pos = wb.sheetnames.index("bg_noise")
    del wb["bg_noise"]
    s = wb.create_sheet("bg_noise", pos)
else:
    s = wb.create_sheet("bg_noise")

# A-weighting as a row in utils (SUMPRODUCT cannot add a row and a column without array formulas)
u = wb["utils"]
u["A35"] = "A-weighting as a row (copy of B2:B32, used by bg_noise Overall A)"
u["A35"].font = BOLD
for k in range(31):
    u.cell(35, C0 + k, f"=B{2 + k}")

s["A1"] = "Background noise, 1/3-octave Leq"
s["A1"].font = BOLD
s["A2"] = "Microphone"
for k, f in enumerate(freqs):
    s.cell(2, C0 + k, float(f))
for c, h in zip(OV, ("Overall Z, 50 Hz–10 kHz [dB]", "Overall A, 50 Hz–10 kHz [dB]", "Overall Z, 20 Hz–20 kHz [dB]", "Overall A, 20 Hz–20 kHz [dB]")):
    s.cell(2, c, h)
for c in s[2]:
    c.font = BOLD

def title(r, text):
    s.cell(r, 1, text).font = BOLD

def overall_cells(r, fmt="0.0"):
    rg = f"{FIRST}{r}:{LAST}{r}"
    s.cell(r, OV[0], f"=10*LOG10(SUMPRODUCT({IN}*10^({rg}/10)))")
    s.cell(r, OV[1], f"=10*LOG10(SUMPRODUCT({IN}*10^(({rg}+{AROW})/10)))")
    s.cell(r, OV[2], f"=10*LOG10(SUMPRODUCT(10^({rg}/10)))")
    s.cell(r, OV[3], f"=10*LOG10(SUMPRODUCT(10^(({rg}+{AROW})/10)))")
    for c in OV:
        s.cell(r, c).number_format = fmt

def surface_row(r, r1, r9):
    s.cell(r, 1, SURF)
    for c in range(C0, C1 + 1):
        L = col(c)
        s.cell(r, c, f"=10*LOG10(SUMPRODUCT({W},10^({L}{r1}:{L}{r9}/10)))").number_format = "0.0"
    overall_cells(r)

def energy_mean(cells):
    return "=10*LOG10((" + "+".join(f"10^({c}/10)" for c in cells) + f")/{len(cells)})"

r = 3
rows = {}   # rows[bg, t] = (first mic row, surface row); rows[bg, 'mean'] likewise; ('std') row
for bg, _ in BGS:
    for t in (1, 2, 3):
        title(r, f"{bg} – take {t} – Leq [dBFS]")
        rf = r + 1
        for i in range(9):
            s.cell(rf + i, 1, f"M{i+1}")
            for k in range(31):
                s.cell(rf + i, C0 + k, float(dbfs[bg, t][i, k])).number_format = "0.0"
        r = rf + 10
        title(r, f"{bg} – take {t} – Leq [dB SPL, Z]")
        rs = r + 1
        for i in range(9):
            s.cell(rs + i, 1, f"M{i+1}")
            for c in range(C0, C1 + 1):
                s.cell(rs + i, c, f"={col(c)}{rf + i}+calibration!${col(2 + i)}$5").number_format = "0.0"
            overall_cells(rs + i)
        surface_row(rs + 9, rs, rs + 8)
        rows[bg, t] = (rs, rs + 9)
        r = rs + 11
    title(r, f"{bg} – mean of 3 takes [dB SPL, Z]")
    rm = r + 1
    for i in range(9):
        s.cell(rm + i, 1, f"M{i+1}")
        for c in range(C0, C1 + 1):
            s.cell(rm + i, c, energy_mean([f"{col(c)}{rows[bg, t][0] + i}" for t in (1, 2, 3)])).number_format = "0.0"
        overall_cells(rm + i)
    s.cell(rm + 9, 1, SURF)
    for c in range(C0, C1 + 1):
        s.cell(rm + 9, c, energy_mean([f"{col(c)}{rows[bg, t][1]}" for t in (1, 2, 3)])).number_format = "0.0"
    overall_cells(rm + 9)
    rows[bg, "mean"] = (rm, rm + 9)
    r = rm + 11
    title(r, f"{bg} – std of 3 takes [dB]")
    s.cell(r + 1, 1, "Surface average")
    for c in range(C0, C1 + 1):
        s.cell(r + 1, c, "=STDEV(" + ",".join(f"{col(c)}{rows[bg, t][1]}" for t in (1, 2, 3)) + ")").number_format = "0.00"
    for c in OV:   # std of the 3 per-take overall levels (not of the bands)
        s.cell(r + 1, c, "=STDEV(" + ",".join(f"{col(c)}{rows[bg, t][1]}" for t in (1, 2, 3)) + ")").number_format = "0.00"
    rows[bg, "std"] = (r + 1, r + 1)
    r += 3

title(r, "FINAL − INITIAL (surface average of means) [dB]")
s.cell(r + 1, 1, "FINAL − INITIAL")
for c in range(C0, C1 + 1):
    s.cell(r + 1, c, f"={col(c)}{rows['FINAL', 'mean'][1]}-{col(c)}{rows['INITIAL', 'mean'][1]}").number_format = "0.00"
for c in OV:
    s.cell(r + 1, c, f"={col(c)}{rows['FINAL', 'mean'][1]}-{col(c)}{rows['INITIAL', 'mean'][1]}").number_format = "0.00"
rows["diff"] = r + 1
s.cell(r + 3, 1, "Background measured at the start (INITIAL) and end (FINAL) of the session; each 60 s recording split into "
                 "three 20 s takes (same interval as the source, ISO 3744 §8.2.1). K1 uses the FINAL background, mean of 3 "
                 "takes (authors' decision).")
s.column_dimensions["A"].width = 48
s.freeze_panes = "B3"

# ---------- Python check ----------
K = np.array([94.0 - leq_bands(*read_trimmed(MEDIA / f"cal_mic_{i}.wav", 0.050))[1][np.argmin(abs(freqs - 1000))]
              for i in range(1, 10)])
sin22, sin67 = np.sin(np.radians(22.5)), np.sin(np.radians(67.5))
areas = np.array([np.pi / 2 + 2 * np.pi * sin22 / 4] * 4 + [2 * np.pi * (sin67 - sin22) / 4] * 4 + [2 * np.pi * (1 - sin67)])
w = areas / areas.sum()
ref = {("INITIAL", 1): 66.86, ("INITIAL", 2): 66.31, ("INITIAL", 3): 64.97,
       ("FINAL", 1): 63.21, ("FINAL", 2): 61.65, ("FINAL", 3): 62.87}
surf = {k: 10 * np.log10((w[:, None] * 10 ** ((v + K[:, None]) / 10)).sum(axis=0)) for k, v in dbfs.items()}
for k, v in surf.items():
    z = overall(v)
    print(f"{k[0]} take {k[1]}: Z = {z:.2f} dB, A = {overall(v, A_WEIGHTING):.2f} dB(A)")
    assert abs(z - ref[k]) <= 0.05, f"{k}: {z:.2f} vs {ref[k]}"
for bg, _ in BGS:
    m = 10 * np.log10(np.mean([10 ** (surf[bg, t] / 10) for t in (1, 2, 3)], axis=0))
    print(f"{bg} mean: Z = {overall(m):.2f} dB, A = {overall(m, A_WEIGHTING):.2f} dB(A)")

try:
    wb.save(DEST)
except PermissionError:
    sys.exit(f"ERROR: {DEST.name} is open in Excel, close it and rerun (nothing saved).")
print("Saved:", DEST, wb.sheetnames)
for k, v in rows.items():
    print(k, v)

wb2 = load_workbook(DEST)
b = wb2["bg_noise"]
rs, sr = rows["INITIAL", 1]
for cell in (f"B{rs}", f"B{sr}", f"{col(OV[1])}{sr}", f"{col(OV[1])}{rows['diff']}"):
    print(cell, b[cell].value)
print("geometry F2:F10", [wb2["geometry"].cell(i, 6).value for i in (2, 10)], "calibration row5", [wb2["calibration"].cell(5, c).value for c in (1, 2, 10)])
print("utils B35", wb2["utils"]["B35"].value, wb2["utils"]["AF35"].value)
