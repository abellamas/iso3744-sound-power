"""Constants shared by the TP scripts (A-weighting, sigma_R0)."""
# IEC 61672-1 Table 3, A-weighting [dB] at nominal 1/3-octave frequencies [Hz]
A_WEIGHTING = dict(zip(
    [20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000,
     2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000],
    [-50.5, -44.7, -39.4, -34.6, -30.2, -26.2, -22.5, -19.1, -16.1, -13.4, -10.9, -8.6, -6.6, -4.8, -3.2,
     -1.9, -0.8, 0.0, 0.6, 1.0, 1.2, 1.3, 1.2, 1.0, 0.5, -0.1, -1.1, -2.5, -4.3, -6.6, -9.3]))

# ISO 3744:2010 Table 2 (§9.4), grade 2. Outside 100-10000 Hz the standard gives no value (pending decision).
SIGMA_R0 = {f: 3.0 for f in (100, 125, 160)} | {f: 2.0 for f in (200, 250, 315)} \
    | {f: 1.5 for f in (400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000)} \
    | {f: 2.5 for f in (6300, 8000, 10000)}
SIGMA_R0_A = 1.5


if __name__ == '__main__':
    assert len(A_WEIGHTING) == 31 and A_WEIGHTING[1000] == 0
    print("utils OK")
