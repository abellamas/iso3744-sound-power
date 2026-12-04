"""Overall level from band levels."""
import numpy as np


def overall(levels_db, weighting=None):
    """Energetic sum [dB] of band levels, optionally adding a weighting (array or dict, aligned with the bands)."""
    L = np.asarray(levels_db, float)
    if weighting is not None:
        L = L + np.asarray(list(weighting.values()) if isinstance(weighting, dict) else weighting, float)
    return float(10 * np.log10(np.sum(10 ** (L / 10))))


if __name__ == '__main__':
    from utils import A_WEIGHTING
    assert abs(overall(np.zeros(31)) - 10 * np.log10(31)) < 1e-12
    assert abs(overall(np.zeros(31), A_WEIGHTING) - overall(list(A_WEIGHTING.values()))) < 1e-12
    print("global_levels OK")
