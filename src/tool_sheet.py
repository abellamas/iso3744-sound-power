"""Build a tool sheet in measures.xlsx with the full ISO 3744 calculation (mics in rows, 1/3-octave bands in columns).
Python writes only the measured dBFS and the max-level microphone; everything else is an Excel formula.
Reusable: build_tool_sheet(sheet_name, file_prefix). Then run results.py to refresh the summary sheet."""
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as col

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import MEDIA, XLSX as DEST, TOOLS
from utils import A_WEIGHTING
from spectrum import read_trimmed, leq_bands
from global_levels import overall

BOLD = Font(bold=True)
C0, C1 = 2, 32                       # bands B..AF
OV = (33, 34, 35, 36)                # AG Z 50-10k, AH A 50-10k, AI Z 20-20k, AJ A 20-20k
NOTE = 38                            # AL notes
FIRST, LAST = col(C0), col(C1)
W = "geometry!$F$2:$F$10"
AROW = "utils!$B$35:$AF$35"
FR = f"${FIRST}$2:${LAST}$2"
IN = f"({FR}>=50)*({FR}<=10000)"
HEAD = ["Overall Z, 50 Hz–10 kHz [dB]", "Overall A, 50 Hz–10 kHz [dB]", "Overall Z, 20 Hz–20 kHz [dB]", "Overall A, 20 Hz–20 kHz [dB]"]
SIG_MIN, SIG_A = 0.5, 1.5


def k1(dl):  # ISO 3744 §8.2.3 (python mirror of the Excel formula)
    return np.where(dl > 15, 0.0, np.where(dl >= 6, -10 * np.log10(1 - 10 ** (-0.1 * np.maximum(dl, 6))), 1.3))


def calib_k():
    out = []
    for i in range(1, 10):
        f, L = leq_bands(*read_trimmed(MEDIA / f"cal_mic_{i}.wav", 0.050))
        out.append(94.0 - L[np.argmin(abs(f - 1000))])
    return np.array(out)


def surface_weights():
    s22, s67 = np.sin(np.radians(22.5)), np.sin(np.radians(67.5))
    a = np.array([np.pi / 2 + 2 * np.pi * s22 / 4] * 4 + [2 * np.pi * (s67 - s22) / 4] * 4 + [2 * np.pi * (1 - s67)])
    return a / a.sum()


def bg_final_mic(K):
    """Python background: FINAL, energetic mean of 3 takes per mic [dB SPL] (bg_noise reads the full 20 s, untrimmed)."""
    spl = []
    for t in (1, 2, 3):
        L = []
        for i in range(1, 10):
            x, fs = sf.read(MEDIA / f"ruido_final_toma_{t}_mic_{i}.wav")
            L.append(leq_bands(x[:, 0] if x.ndim > 1 else x, fs)[1])
        spl.append(np.array(L) + K[:, None])
    return 10 * np.log10(np.mean([10 ** (s / 10) for s in spl], axis=0))


def measure(file_prefix):
    dbfs, freqs = [], None
    for t in (1, 2, 3):
        rows = []
        for i in range(1, 10):
            freqs, L = leq_bands(*read_trimmed(MEDIA / f"{file_prefix}_toma_{t}_mic_{i}.wav"))
            rows.append(L)
        dbfs.append(np.array(rows))
    return np.array(dbfs), freqs          # (3, 9, 31)


def build_tool_sheet(sheet_name, file_prefix):
    dbfs, freqs = measure(file_prefix)
    K = calib_k()
    spl = dbfs + K[None, :, None]
    sel = (freqs >= 50) & (freqs <= 10000)
    aw = np.array(list(A_WEIGHTING.values()))
    meanA = [overall(10 * np.log10(np.mean(10 ** (spl[:, i, :] / 10), axis=0))[sel], aw[sel]) for i in range(9)]
    maxmic = f"M{int(np.argmax(meanA)) + 1}"

    wb = load_workbook(DEST)
    bg = wb["bg_noise"]
    lab = {bg.cell(r, 1).value: r for r in range(1, bg.max_row + 1) if bg.cell(r, 1).value}
    bgm = lab["FINAL – mean of 3 takes [dB SPL, Z]"] + 1          # first mic row of FINAL mean block
    bgs = bgm + 9                                                 # its surface average row
    assert bg.cell(bgs, 1).value.startswith("Surface average")
    pos = wb.sheetnames.index(sheet_name) if sheet_name in wb.sheetnames else None
    if pos is not None:
        del wb[sheet_name]
    s = wb.create_sheet(sheet_name, pos if pos is not None else len(wb.sheetnames))

    def put(r, c, v, fmt="0.0"):
        s.cell(r, c, v).number_format = fmt

    def title(r, text):
        s.cell(r, 1, text).font = BOLD

    def overall_cells(r, fmt="0.0"):
        rg = f"{FIRST}{r}:{LAST}{r}"
        put(r, OV[0], f"=10*LOG10(SUMPRODUCT({IN}*10^({rg}/10)))", fmt)
        put(r, OV[1], f"=10*LOG10(SUMPRODUCT({IN}*10^(({rg}+{AROW})/10)))", fmt)
        put(r, OV[2], f"=10*LOG10(SUMPRODUCT(10^({rg}/10)))", fmt)
        put(r, OV[3], f"=10*LOG10(SUMPRODUCT(10^(({rg}+{AROW})/10)))", fmt)

    def band_row(r, label, fn, fmt="0.0", ov=True, cols=range(C0, C1 + 1)):
        s.cell(r, 1, label)
        for c in cols:
            put(r, c, fn(col(c)), fmt)
        if ov:
            overall_cells(r, fmt)

    ALLC = range(C0, OV[-1] + 1)
    s["A1"] = f"{sheet_name} – ISO 3744 sound power level (microphones in rows, 1/3-octave bands in columns)"
    s["A1"].font = BOLD
    s["A2"] = "Row"
    for k, f in enumerate(freqs):
        s.cell(2, C0 + k, float(f))
    for c, h in zip(OV, HEAD):
        s.cell(2, c, h)
    for c in s[2]:
        c.font = BOLD
    s.cell(2, NOTE, "Notes").font = BOLD

    # ---- inputs (rows 3-8) ----
    title(3, "Inputs")
    s["A4"], s["B4"], s["C4"] = "K2 [dB]", 0, "open terrace, assumed 0 dB (see report)"
    s["A5"], s["B5"] = "S [m²]", "=geometry!E11"
    s["A6"], s["B6"] = "S0 [m²]", 1
    s["A7"], s["B7"], s["C7"] = "Max-level microphone (§9.2)", maxmic, "highest Overall A (50 Hz–10 kHz, energetic mean of 3 takes, dB SPL), written from Python"
    s["A8"], s["B8"], s["C8"] = "sigma_omc minimum [dB]", SIG_MIN, "ISO 3744 §9.2 NOTE, stable source, no remounting between takes"
    K2, S, S0, MM, SMIN = "$B$4", "$B$5", "$B$6", "$B$7", "$B$8"
    IDX = f"VALUE(MID({MM},2,2))"
    SUMMARY = 10                                           # rows 10-14
    TK = (1, 2, 3)
    r = 16

    def sec(text):
        nonlocal r
        title(r, text)
        r += 1
        return r

    def sd(L, rows):
        return "=STDEV(" + ",".join(f"{L}{x}" for x in rows) + ")"

    # 1. dBFS (Python values)
    R1 = sec("1. Leq [dBFS]")
    for t in TK:
        for i in range(9):
            s.cell(r, 1, f"T{t} M{i+1}")
            for k in range(31):
                put(r, C0 + k, float(dbfs[t - 1, i, k]))
            r += 1
    r += 1
    # 2. dB SPL
    R2 = sec("2. Leq [dB SPL] = dBFS + K (sheet calibration)")
    for t in TK:
        for i in range(9):
            k = (t - 1) * 9 + i
            band_row(r, f"T{t} M{i+1}", lambda L, i=i, k=k: f"={L}{R1 + k}+calibration!${col(2 + i)}$5")
            r += 1
    r += 1
    sp = lambda t: R2 + 9 * (t - 1)                       # first mic row of take t in section 2
    # 3. surface average
    R3 = sec("3. Surface average L'p [dB SPL] (area-weighted, ISO 3744 eq. 14)")
    for t in TK:
        band_row(r, f"T{t}", lambda L, t=t: f"=10*LOG10(SUMPRODUCT({W},10^({L}{sp(t)}:{L}{sp(t) + 8}/10)))")
        r += 1
    R3m = r
    band_row(r, "Mean", lambda L: "=10*LOG10((" + "+".join(f"10^({L}{R3 + t}/10)" for t in range(3)) + ")/3)", ov=False, cols=ALLC)
    s.cell(r, NOTE, "Energetic mean of 3 takes (overall: energetic mean of the 3 overall levels)")
    r += 1
    band_row(r, "Std", lambda L: sd(L, [R3 + t for t in range(3)]), "0.00", False, ALLC)
    s.cell(r, NOTE, "STDEV of 3 takes (overall: STDEV of the 3 overall levels)")
    r += 2
    # 4. background
    R4 = sec("4. Background L'p,B [dB SPL] (bg_noise, FINAL mean)")
    band_row(r, "Mean of 3 takes", lambda L: f"=bg_noise!{L}{bgs}")
    r += 2
    # 5. K1
    R5 = sec("5. Background correction K1 [dB] (ISO 3744 §8.2.3)")
    for t in TK:
        band_row(r, f"ΔL T{t}", lambda L, t=t: f"={L}{R3 + t - 1}-{L}{R4}", ov=False)
        r += 1
    RK = r
    for t in TK:
        band_row(r, f"K1 T{t}", lambda L, t=t: f"=IF({L}{R5 + t - 1}>15,0,IF({L}{R5 + t - 1}>=6,-10*LOG10(1-10^(-0.1*{L}{R5 + t - 1})),1.3))", "0.00", False)
        r += 1
    R_rp = r
    band_row(r, "Reduced precision (ΔL < 6 dB)", lambda L: "=IF(OR(" + ",".join(f"{L}{R5 + t}<6" for t in range(3)) + '),"*","")', "General", False)
    s.cell(r, NOTE, "* marks bands where ΔL < 6 dB in any take")
    r += 2
    # 6. L_W
    R6 = sec("6. Sound power level L_W [dB] = L'p − K1 − K2 + 10·log10(S/S0)")
    for t in TK:
        band_row(r, f"T{t}", lambda L, t=t: f"={L}{R3 + t - 1}-{L}{RK + t - 1}-{K2}+10*LOG10({S}/{S0})")
        r += 1
    R_mean = r
    band_row(r, "Mean", lambda L: "=10*LOG10((" + "+".join(f"10^({L}{R6 + t}/10)" for t in range(3)) + ")/3)", ov=False, cols=ALLC)
    s.cell(r, NOTE, "Energetic mean of 3 takes")
    r += 1
    R_std = r
    band_row(r, "Std", lambda L: sd(L, [R6 + t for t in range(3)]), "0.00", False, ALLC)
    s.cell(r, NOTE, "STDEV of 3 takes (overall: STDEV of the 3 overall levels)")
    r += 2
    # 7. uncertainty
    sec("7. Uncertainty (ISO 3744 §9)")
    s.cell(r, 1, f'="Max-level mic: "&{MM}')
    r += 1
    RL = r
    for t in TK:
        def fm(L, t=t):
            X = f"INDEX({L}{sp(t)}:{L}{sp(t) + 8},{IDX})"
            d = f"({X}-INDEX(bg_noise!{L}{bgm}:{L}{bgm + 8},{IDX}))"
            return f"={X}-IF({d}>15,0,IF({d}>=6,-10*LOG10(1-10^(-0.1*{d})),1.3))-{K2}"
        band_row(r, f"L'p corrected T{t} (max-level mic)", fm)
        r += 1
    R_sm = r
    band_row(r, "σomc measured", lambda L: sd(L, [RL + t for t in range(3)]), "0.00", False, ALLC)
    r += 1
    R_su = r
    band_row(r, "σomc used (min 0.5 dB)", lambda L: f"=MAX({L}{R_sm},{SMIN})", "0.00", False, ALLC)
    s.cell(r, NOTE, "ISO 3744 §9.2 NOTE, minimum 0.5 dB for a stable source, no remounting between takes")
    r += 1
    R_r0 = r
    band_row(r, "σR0", lambda L: "", "0.00", False, ALLC)
    s.cell(r, NOTE, "ISO 3744 Table 2 (grade 2). 50, 63 and 80 Hz 3.0 dB, extrapolated, not given by ISO 3744. Overall A is sigma_R0 A. Overall Z assumed, not given by ISO 3744. Empty outside 50 Hz–10 kHz")
    for k in range(31):
        L = col(C0 + k)
        put(R_r0, C0 + k, f'=IF(AND({L}$2>=50,{L}$2<=10000),IF(ISNUMBER(iso3744_tables!$B${2 + k}),iso3744_tables!$B${2 + k},3),"")', "0.00")
    for c in OV[2:]:
        s.cell(R_r0, c).value = None
    put(R_r0, OV[0], "=iso3744_tables!$E$1", "0.00")
    put(R_r0, OV[1], "=iso3744_tables!$E$1", "0.00")
    r += 1
    R_tot = r
    band_row(r, "σtot", lambda L: f'=IF({L}{R_r0}="","",SQRT({L}{R_r0}^2+{L}{R_su}^2))', "0.00", False, ALLC)
    s.cell(r, NOTE, "SQRT(σR0² + σomc²)")
    r += 1
    R_U = r
    band_row(r, "U (k = 2)", lambda L: f'=IF({L}{R_tot}="","",2*{L}{R_tot})', "0.00", False, ALLC)
    s.cell(r, NOTE, "2·σtot")

    # ---- summary ----
    title(SUMMARY, "Summary")
    items = [("L_WZ (50 Hz–10 kHz) mean [dB]", f"={col(OV[0])}{R_mean}", "0.0"),
             ("L_WZ (50 Hz–10 kHz) U (k = 2) [dB]", f"={col(OV[0])}{R_U}", "0.0"),
             ("L_WA (50 Hz–10 kHz) mean [dB]", f"={col(OV[1])}{R_mean}", "0.0"),
             ("L_WA (50 Hz–10 kHz) U (k = 2) [dB]", f"={col(OV[1])}{R_U}", "0.0")]
    for i, (a, f, fmt) in enumerate(items):
        s.cell(SUMMARY + 1 + i, 1, a)
        put(SUMMARY + 1 + i, 2, f, fmt)
    s.column_dimensions["A"].width = 52
    s.freeze_panes = "B3"

    # ---- independent python check ----
    w = surface_weights()
    bgmic = bg_final_mic(K)
    bgsurf = 10 * np.log10((w[:, None] * 10 ** (bgmic / 10)).sum(axis=0))
    mi = int(maxmic[1:]) - 1
    lw, lpm = [], []
    for t in range(3):
        st = 10 * np.log10((w[:, None] * 10 ** (spl[t] / 10)).sum(axis=0))
        lw.append(st - k1(st - bgsurf) + 10 * np.log10(4 * np.pi))
        lpm.append(spl[t, mi] - k1(spl[t, mi] - bgmic[mi]))
    lwA = [overall(x[sel], aw[sel]) for x in lw]
    lwZ = [overall(x[sel]) for x in lw]
    mA = 10 * np.log10(np.mean(10 ** (np.array(lwA) / 10)))
    mZ = 10 * np.log10(np.mean(10 ** (np.array(lwZ) / 10)))
    somc = float(np.std([overall(x[sel], aw[sel]) for x in lpm], ddof=1))
    U = 2 * np.hypot(SIG_A, max(somc, SIG_MIN))
    print(f"{sheet_name}: L_WA per take {np.round(lwA, 2)}, mean {mA:.2f} dB(A)")
    print(f"{sheet_name}: L_WZ per take {np.round(lwZ, 2)}, mean {mZ:.2f} dB")
    print(f"max-level mic {maxmic}, sigma_omc measured (A) {somc:.3f} dB, U (A) {U:.2f} dB")
    assert 70 <= mA <= 130, mA

    try:
        wb.save(DEST)
    except PermissionError:
        sys.exit(f"ERROR: {DEST.name} is open in Excel, close it and rerun (nothing saved).")
    print("Saved", DEST, wb.sheetnames)
    print(dict(mean=R_mean, std=R_std, sm=R_sm, su=R_su, r0=R_r0, tot=R_tot, U=R_U, rp=R_rp), "summary", SUMMARY, "bg rows", bgm, bgs)
    w2 = load_workbook(DEST)[sheet_name]
    for c in (f"B{RK}", f"B{R6}", f"{col(OV[1])}{R_sm}", f"{col(OV[1])}{R_U}"):
        print(c, w2[c].value)


if __name__ == "__main__":
    for t in TOOLS:
        build_tool_sheet(t["sheet"], t["prefix"])
