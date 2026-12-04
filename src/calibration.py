"""Calibration sheet of the 9 microphones (1 kHz calibrator, 94 dB SPL) in measures.xlsx."""
import sys
from pathlib import Path
import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as col

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import MEDIA, XLSX as DEST
from spectrum import read_trimmed, leq_bands

SHEET = "calibration"
REF, MARGEN = 94.0, 0.050

med, sinfil = [], []
for i in range(1, 10):
    x, fs = read_trimmed(MEDIA / f"cal_mic_{i}.wav", MARGEN)
    print(f"M{i}: trimmed to {len(x)} samples (fs={fs})")
    f, L = leq_bands(x, fs)
    med.append(float(L[np.argmin(abs(f - 1000))]))
    sinfil.append(float(20 * np.log10(np.sqrt(np.mean(x ** 2)))))

# Control checks in Python (formulas are not evaluated on save)
for i in range(9):
    K, dif = REF - med[i], sinfil[i] - med[i]
    if not 100 <= K <= 120 or abs(dif) >= 1:
        print(f"WARNING M{i+1}: K={K:.2f} diff={dif:.2f}")

if DEST.exists():
    wb = load_workbook(DEST)
    if SHEET in wb.sheetnames:
        pos = wb.sheetnames.index(SHEET)
        del wb[SHEET]
        ws = wb.create_sheet(SHEET, pos)
    else:
        ws = wb.create_sheet(SHEET)
else:
    wb = Workbook(); ws = wb.active; ws.title = SHEET

ws.append(["", *[f"M{i}" for i in range(1, 10)]])
ws.append(["Measured level, 1 kHz 1/3-octave band (IEC 61260-1) [dBFS]", *med])
ws.append(["Measured level, unfiltered (broadband) [dBFS]", *sinfil])
ws.append(["Calibrator reference level [dB SPL]", *[REF] * 9])
ws.append(["Calibration factor K = Ref − 1 kHz level [dB]", *[f"={col(c)}4-{col(c)}2" for c in range(2, 11)]])
ws.append(["Check: unfiltered − 1 kHz [dB]", *[f"={col(c)}3-{col(c)}2" for c in range(2, 11)]])
for c in ws[1]:
    c.font = Font(bold=True)
for row in ws.iter_rows(min_row=2, max_row=6, min_col=2, max_col=10):
    for c in row:
        c.number_format = "0.00"
ws["A8"] = "dBFS = 20·log10(x_rms / 1), x in full-scale units. Trailing digital zeros (1 s) removed. Add K to a dBFS level to obtain dB SPL. Calibrator: Svantek SV 30A, 1 kHz, 94 dB SPL."
ws.column_dimensions["A"].width = 56

try:
    wb.save(DEST)
except PermissionError:
    sys.exit(f"ERROR: {DEST.name} is open in Excel, close it and rerun (nothing saved).")
print("Saved:", DEST, f"[{SHEET}]")
