"""1/3-octave spectrum in dBFS of a wav file."""
import sys
from pathlib import Path
import numpy as np, soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from filterbank import FilterBank


def read_trimmed(path, margin=0.050):
    """Read a wav (first channel), dropping trailing digital zeros plus `margin` seconds. Returns (x, fs)."""
    x, fs = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    return x[:np.flatnonzero(x)[-1] + 1 - int(margin * fs)], fs


def leq_bands(x, fs):
    """1/3-octave Leq [dBFS] (p_ref = 1). Returns (nominal frequencies, levels)."""
    return FilterBank(sr=fs, bands='1/3').leq(x, p_ref=1.0)


if __name__ == '__main__':
    fs = 48000
    x = np.sin(2 * np.pi * 1000 * np.arange(fs) / fs)  # unit sine, rms = 1/sqrt(2) -> -3.01 dBFS
    f, L = leq_bands(x, fs)
    assert len(f) == 31 and abs(L[np.argmin(abs(f - 1000))] + 3.01) < 0.1
    print("spectrum OK")
