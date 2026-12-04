"""Split background-noise wavs (60 s useful) into 3 takes of 20 s, then check and print surface Leq Z."""
import sys
from pathlib import Path
import numpy as np, soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from config import MEDIA
from spectrum import read_trimmed, leq_bands
from global_levels import overall

T = 20
sin22, sin67 = np.sin(np.radians(22.5)), np.sin(np.radians(67.5))
areas = np.array([np.pi / 2 + 2 * np.pi * sin22 / 4] * 4 + [2 * np.pi * (sin67 - sin22) / 4] * 4 + [2 * np.pi * (1 - sin67)])
w = areas / areas.sum()

# K = 94 - 1 kHz level of the calibrator, as in calibration.py
K = []
for i in range(1, 10):
    f, L = leq_bands(*read_trimmed(MEDIA / f"cal_mic_{i}.wav", 0.050))
    K.append(94.0 - L[np.argmin(abs(f - 1000))])
K = np.array(K)

for tag in ("inicial", "final"):
    bands = {t: [] for t in (1, 2, 3)}
    for i in range(1, 10):
        src = MEDIA / f"ruido_{tag}_mic_{i}.wav"
        info = sf.info(src)
        fs, st = info.samplerate, info.subtype
        dt = 'int32' if st in ('PCM_24', 'PCM_32') else 'int16' if st == 'PCM_16' else 'float64'
        x, _ = sf.read(src, dtype=dt, always_2d=True)
        assert len(x) >= 60 * fs, f"{src.name} too short"
        assert np.flatnonzero(x[:60 * fs].any(axis=1))[-1] >= 59.9 * fs, f"{src.name} ends in zeros before 60 s"
        for t in (1, 2, 3):
            dst = MEDIA / f"ruido_{tag}_toma_{t}_mic_{i}.wav"
            seg = x[(t - 1) * T * fs:t * T * fs]
            if dst.exists():
                print("SKIP (exists):", dst.name)
            else:
                sf.write(dst, seg, fs, subtype=st)
            y, fy = sf.read(dst, dtype=dt, always_2d=True)
            assert fy == fs and sf.info(dst).subtype == st and len(y) == T * fs and np.array_equal(y, seg), dst.name
            f, L = leq_bands(sf.read(dst)[0].reshape(len(seg), -1)[:, 0], fs)
            bands[t].append(L)
    print(f"subtype={st}, fs={fs}")
    lv = []
    for t in (1, 2, 3):
        Ld = np.array(bands[t]).T + K  # (31, 9) dB SPL
        surf = 10 * np.log10((w * 10 ** (Ld / 10)).sum(axis=1))
        lv.append(overall(surf))
        print(f"{tag} toma {t}: Leq Z = {lv[-1]:.2f} dB SPL")
    print(f"{tag}: max difference between takes = {max(lv) - min(lv):.2f} dB")
