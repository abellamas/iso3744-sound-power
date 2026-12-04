"""Rutas y lista de herramientas centralizadas."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = Path(os.environ.get("ISO3744_MEDIA", ROOT / "data" / "media"))
SVAN = ROOT / "data" / "svan"
OUT = ROOT / "output"
XLSX = OUT / "measures.xlsx"
FIG = OUT / "figures"
TABLES = OUT / "tables"
for _d in (OUT, FIG, TABLES):
    _d.mkdir(parents=True, exist_ok=True)

# Herramientas posibles: prefijo de los .wav, hoja del Excel, etiqueta, etiqueta LaTeX, tag de figuras,
# micrófono usado en tonalidad, L_WA esperado (3744 / referencia), declarado (L_WA, K)
ALL_TOOLS = [
    dict(prefix="black_decker_tb550", sheet="TB550", label="TB550", tex="Black \\& Decker TB550", tag="tb550", tonmic=4,
         expect=(95.72, 96.07), decl=(104.5, 5)),
    dict(prefix="skil_6555", sheet="Skil6555", label="Skil 6555", tex="Skil 6555", tag="skil6555", tonmic=2,
         expect=(93.68, 94.12), decl=(104.0, 3)),
    dict(prefix="skil_2211", sheet="Skil2211", label="Skil 2211", tex="Skil 2211", tag="skil2211", tonmic=9,
         expect=(73.91, 72.93), decl=None),
    dict(prefix="dremel", sheet="Dremel395", label="Dremel 395", tex="Dremel MultiPro 395", tag="dremel395", tonmic=5,
         expect=(78.86, 77.88), decl=(88.1, 3)),
]
# Solo las herramientas cuyos archivos existen en MEDIA
TOOLS = [t for t in ALL_TOOLS if (MEDIA / f"{t['prefix']}_toma_1_mic_1.wav").exists()]
