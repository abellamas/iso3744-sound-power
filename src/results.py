"""Add/rebuild sheet `results` in measures.xlsx. Every value is a formula pointing at bg_noise (rows found by label)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import XLSX as DEST, TOOLS as _TOOLS
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as col

wb = load_workbook(DEST)
bg = wb["bg_noise"]
lab = {bg.cell(r, 1).value: r for r in range(1, bg.max_row + 1) if bg.cell(r, 1).value}
find = lambda text: lab[text]
R = {}
for k in ("INITIAL", "FINAL"):
    R[k, "mean"] = find(f"{k} – mean of 3 takes [dB SPL, Z]") + 10   # surface average row of the mean block
    R[k, "std"] = find(f"{k} – std of 3 takes [dB]") + 1
R["diff"] = find("FINAL − INITIAL")
assert bg.cell(R["INITIAL", "mean"], 1).value.startswith("Surface average")
assert bg.cell(R["FINAL", "std"], 1).value == "Surface average"

if "results" in wb.sheetnames:
    del wb["results"]
s = wb.create_sheet("results", wb.sheetnames.index("bg_noise") + 1)
B = Font(bold=True)
s["A1"] = "Results summary"; s["A1"].font = B
s["A2"], s["B2"] = "Background noise", "Quantity"
for k in range(31):
    s.cell(2, 3 + k, f"=bg_noise!{col(2 + k)}2")      # nominal 1/3-octave centre frequencies [Hz]
for c, h in zip((34, 35, 36, 37), ("Overall Z, 50 Hz–10 kHz [dB]", "Overall A, 50 Hz–10 kHz [dB]", "Overall Z, 20 Hz–20 kHz [dB]", "Overall A, 20 Hz–20 kHz [dB]")):
    s.cell(2, c, h)
for c in s[2]:
    c.font = B

rows = [("Background INITIAL – surface average Leq (mean of 3 takes) [dB SPL]", R["INITIAL", "mean"], "0.0"),
        ("Background INITIAL – std of 3 takes [dB]", R["INITIAL", "std"], "0.00"),
        ("Background FINAL – surface average Leq (mean of 3 takes) [dB SPL]", R["FINAL", "mean"], "0.0"),
        ("Background FINAL – std of 3 takes [dB]", R["FINAL", "std"], "0.00"),
        ("FINAL − INITIAL [dB]", R["diff"], "0.00")]
for i, (text, src, fmt) in enumerate(rows):
    r = 3 + i
    s.cell(r, 1, text)
    s.cell(r, 2, "Leq [dB SPL]" if fmt == "0.0" else "Difference [dB]" if "−" in text else "Std [dB]")
    for c in range(3, 38):                      # C..AG <- bg_noise B..AF, AH..AK <- AG..AJ
        s.cell(r, c, f"=bg_noise!{col(c - 1)}{src}").number_format = fmt
    if "FINAL – surface" in text:               # used for K1
        for c in s[r]:
            c.font = B; c.fill = PatternFill("solid", fgColor="FFF2CC")
s["A10"] = "Tools – sound power level L_W"; s["A10"].font = B
TOOLS = [t["sheet"] for t in _TOOLS]                                # sheets built by tool_sheet.py
r = 11
for name in TOOLS:
    if name not in wb.sheetnames:
        continue
    ts = wb[name]
    tl = {ts.cell(i, 1).value: i for i in range(1, ts.max_row + 1) if ts.cell(i, 1).value}
    sec3 = next(i for i in range(1, ts.max_row + 1) if str(ts.cell(i, 1).value).startswith("3. Surface"))   # T1..T3, Mean, Std follow
    for text, key, fmt in ((f"{name} – surface average L'p, mean of 3 takes [dB SPL]", "SPLMEAN", "0.0"),
                           (f"{name} – surface average L'p, std of 3 takes [dB]", "SPLSTD", "0.00"),
                           (f"{name} – ΔL vs background (mean) [dB]", "DL", "0.0"),
                           (f"{name} – L_W mean of 3 takes [dB]", "Mean", "0.0"),
                           (f"{name} – L_W std of 3 takes [dB]", "Std", "0.00"),
                           (f"{name} – U (k = 2) [dB]", "U (k = 2)", "0.0")):
        s.cell(r, 1, text)
        s.cell(r, 2, "Leq [dB SPL]" if key == "SPLMEAN" else "Difference [dB]" if key == "DL" else "L_W [dB]" if "mean" in text else "Std [dB]" if "std" in text else "U [dB]")
        for c in range(3, 38):                  # C..AG <- B..AF, AH..AK <- AG..AJ (same shift of one column)
            if key == "DL":
                f = f"={col(c)}{r - 2}-{col(c)}5"          # tool L'p mean - background FINAL mean (same column)
            elif key in ("SPLMEAN", "SPLSTD"):
                f = f"={name}!{col(c - 1)}{sec3 + (4 if key == 'SPLMEAN' else 5)}"
            else:
                f = f"={name}!{col(c - 1)}{tl[key]}"
            s.cell(r, c, f).number_format = fmt
        r += 1
if "slm" in wb.sheetnames:                      # SLM next to M2: LAeq of the SLM vs M2 of the array (sheet slm, energy mean of 3 takes)
    sl = wb["slm"]
    take = {sl.cell(i, 9).value: i for i in range(2, sl.max_row + 1) if sl.cell(i, 9).value}
    r += 1
    s.cell(r, 1, "SLM validation (SLM next to M2, LAeq 20 Hz–20 kHz, energy mean of 3 takes)").font = B
    for c, h in zip((2, 3, 4), ("SLM [dB(A)]", "M2 array [dB(A)]", "SLM − M2 [dB]")):
        s.cell(r, c, h).font = B
    first = r + 1
    em = lambda c, rr: "=10*LOG10((" + "+".join(f"10^(slm!{c}{x}/10)" for x in rr) + ")/3)"
    for name in TOOLS:
        rr = [take[f"{name} take {t}"] for t in (1, 2, 3)]
        r += 1
        s.cell(r, 1, name)
        s.cell(r, 2, em("E", rr)).number_format = "0.0"
        s.cell(r, 3, em("K", rr)).number_format = "0.0"
        s.cell(r, 4, f"=B{r}-C{r}").number_format = "0.0"
    r += 1
    s.cell(r, 1, "Mean difference")
    s.cell(r, 4, f"=AVERAGE(D{first}:D{r - 1})").number_format = "0.0"
s.column_dimensions["A"].width = 68
s.column_dimensions["B"].width = 16
s.freeze_panes = "C3"
try:
    wb.save(DEST)
except PermissionError:
    sys.exit("ERROR: measures.xlsx is open in Excel, close it and rerun (nothing saved).")
w = load_workbook(DEST)
print(w.sheetnames, R)
for c in ("C5", "AH5", "AI5", "AH4", "AI8"):
    print(c, w["results"][c].value)
