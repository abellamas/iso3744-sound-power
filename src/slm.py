"""Add sheet 'slm' to measures.xlsx: SVAN 959 results (via leer_svn) vs array microphone M2 (formula links)."""
import sys
from pathlib import Path
import openpyxl
from openpyxl.styles import Font

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import XLSX, SVAN as SVN, TOOLS
sys.path.insert(0, str(AQUI / "leer_sonometro_svan_py"))
from leer_svn import leer, verificar

# (file number, assignment, tool sheet, take) ; sheet "bg:INITIAL"/"bg:FINAL" -> bg_noise block
ROWS = [(234, "Background INITIAL", "bg:INITIAL", 1)]
for n, tool in ((235, "TB550"), (239, "Skil6555"), (242, "Dremel395")):
    ROWS += [(n + t, f"{tool} take {t + 1}", tool, t + 1) for t in range(3)]
ROWS += [(238, "discarded", None, None),
         (245, "Skil2211 take 1", "Skil2211", 1),
         (246, "discarded (probably faulty)", None, None),
         (247, "discarded", None, None),
         (248, "Skil2211 take 2", "Skil2211", 2),
         (249, "Skil2211 take 3", "Skil2211", 3),
         (250, "discarded", None, None),
         (251, "Background FINAL", "bg:FINAL", 1)]
ROWS.sort()
_sheets = {t["sheet"] for t in TOOLS}   # solo las herramientas presentes en MEDIA
ROWS = [r for r in ROWS if r[2] is None or r[2].startswith("bg:") or r[2] in _sheets]


def find(ws, start, label):
    """First row >= start whose column A equals label."""
    return next(r for r in range(start, ws.max_row + 1) if ws.cell(r, 1).value == label)


def m2_ref(wb, sheet, take):
    """Cell reference to M2 overall A (col AJ) in the SPL block, located by label."""
    if sheet.startswith("bg:"):
        ws = wb["bg_noise"]
        h = find(ws, 1, f"{sheet[3:]} – take {take} – Leq [dB SPL, Z]")
        return f"bg_noise!AJ{find(ws, h, 'M2')}"
    ws = wb[sheet]
    h = next(r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value).startswith("2. Leq [dB SPL]"))
    return f"{sheet}!AJ{find(ws, h, f'T{take} M2')}"


def main():
    try:
        open(XLSX, "r+b").close()
    except PermissionError:
        sys.exit("measures.xlsx is open in another program: close it and rerun (nothing saved).")
    wb = openpyxl.load_workbook(XLSX)
    wb.remove(wb["slm"]) if "slm" in wb.sheetnames else None
    ws = wb.create_sheet("slm")
    head = ["File", "Logger", "Start (SLM clock)", "Duration [s]", "LAeq [dB]", "LCeq [dB]", "LZeq [dB]",
            "Logger check [dB]", "Assignment", "Tool sheet / take", "M2 LAeq (array) [dB]", "SLM − M2 [dB]"]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
    for n, text, sheet, take in ROWS:
        d = SVN if sheet else SVN / "descartadas"   # discarded files live in a subfolder
        m = leer(d / f"@S{n}.SVN")
        g = leer(d / (m["asociado"] + ".SVN"))
        p = m["perfiles"]
        r = ws.max_row + 1
        tk = "" if sheet is None else f"{sheet.removeprefix('bg:')} / {take}" if not sheet.startswith("bg:") else f"bg_noise {sheet[3:]} take 1"
        ref = m2_ref(wb, sheet, take) if sheet else None
        ws.append([m["archivo"], g["archivo"], m["inicio"], m["duracion_s"],
                   p["A"]["Leq"] if "A" in p else None, p["C"]["Leq"] if "C" in p else None,
                   p["Z"]["Leq"] if "Z" in p else None, round(verificar(m, g), 2), text, tk,
                   f"={ref}" if ref else None, f"=E{r}-K{r}" if ref else None])
    last = ws.max_row
    tools = [r for r in range(2, last + 1) if ws.cell(r, 10).value and not str(ws.cell(r, 10).value).startswith("bg_noise")
            ]
    ws.append([])
    ws.cell(last + 2, 1, "Mean SLM − M2, tool takes [dB]").font = Font(bold=True)
    ws.cell(last + 2, 12, "=AVERAGE(" + ",".join(f"L{r}" for r in tools) + ")")
    ws.cell(last + 3, 1, "SLM placed next to microphone M2 (one measurement per take). Used to validate the calibration of the array.")
    ws.cell(last + 4, 1, "Note: the SLM internal clock reads 2010 (not set); start times are kept as stored in the files.")
    for r in range(2, last + 3):
        for c in (5, 6, 7, 11):
            ws.cell(r, c).number_format = "0.0"
        for c in (8, 12):
            ws.cell(r, c).number_format = "0.00"
    for i, w in enumerate([13, 13, 20, 13, 11, 11, 11, 17, 36, 20, 21, 15], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    wb.save(XLSX)


main()
