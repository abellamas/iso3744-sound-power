"""Crea output/measures.xlsx con las hojas base geometry, utils e iso3744_tables (el resto lo agregan los demás scripts)."""
import sys
from pathlib import Path
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.workbook.defined_name import DefinedName
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import XLSX
from utils import A_WEIGHTING, SIGMA_R0, SIGMA_R0_A

B = Font(bold=True)
wb = Workbook()
# utils: ponderación A (IEC 61672-1) en columna y copia en fila (B35:AF35)
u = wb.active; u.title = "utils"
u.append(["Band [Hz]", "A-weighting [dB]"]); u["D1"] = "A-weighting: IEC 61672-1, Table 3 (nominal 1/3-octave frequencies)."
for f, a in A_WEIGHTING.items():
    u.append([f, a])
u["A35"] = "A-weighting as a row (copy of B2:B32, used by bg_noise Overall A)"
for k in range(31):
    u.cell(35, 2 + k, f"=B{2 + k}")
# geometry: hemisferio + cilindro, 9 micrófonos (EN 60745-1)
g = wb.create_sheet("geometry")
g.append(["Mic", "Azimuth [deg]", "Elevation [deg]", "Segment", "Area S_i [m²]", "Weight S_i/S"])
sin22, sin67 = "SIN(RADIANS(22.5))", "SIN(RADIANS(67.5))"
mics = [(45, 0), (315, 0), (225, 0), (135, 0), (90, 45), (0, 45), (270, 45), (180, 45), ("–", 90)]
for i, (az, el) in enumerate(mics):
    if el == 0: seg, ar = "0–22.5° band + cylinder", f"=PI()/2+2*PI()*{sin22}/4"
    elif el == 45: seg, ar = "22.5–67.5° band", f"=2*PI()*({sin67}-{sin22})/4"
    else: seg, ar = "67.5–90° cap", f"=2*PI()*(1-{sin67})"
    g.append([f"M{i + 1}", az, el, seg, ar, f"=E{i + 2}/$E$11"])
g["A11"], g["E11"], g["F11"] = "Total", "=SUM(E2:E10)", "=SUM(F2:F10)"
g["A12"], g["E12"] = "S = 4π [m²]", "=4*PI()"
g["A13"], g["E13"] = "Check: total − 4π [m²]", "=E11-4*PI()"
g["A14"] = "Weights as a row (named range weights_row = geometry!$B$16:$J$16)"
for i in range(9):
    g.cell(15, 2 + i, f"M{i + 1}"); g.cell(16, 2 + i, f"=F{i + 2}")
g["A16"] = "Weight S_i/S"
g["A18"] = "Hemisphere (R = 1 m) + cylinder (R = 1 m, h = 1 m), EN 60745-1. Area-weighted average per ISO 3744 §8.2.2.2. Azimuth counter-clockwise, 0° = chuck."
wb.defined_names["weights_row"] = DefinedName("weights_row", attr_text="geometry!$B$16:$J$16")
# iso3744_tables: sigma_R0 (ISO 3744:2010, Tabla 2, grado 2)
t = wb.create_sheet("iso3744_tables")
t.append(["Band [Hz]", "sigma_R0 [dB]", None, "sigma_R0, A-weighted [dB]", SIGMA_R0_A])
for k, f in enumerate(A_WEIGHTING):
    if k: t.append([f])
    else: t["A2"] = f
    if float(f) in SIGMA_R0 and f >= 100:
        t.cell(2 + k, 2, SIGMA_R0[float(f)])
t["D2"] = "ISO 3744:2010, Table 2 (§9.4), grade 2."
for ws in wb: ws["A1"].font = B
XLSX.parent.mkdir(exist_ok=True)
wb.save(XLSX); print("Saved", XLSX, wb.sheetnames)
