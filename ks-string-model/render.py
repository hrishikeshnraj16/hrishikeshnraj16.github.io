"""Render the six guitar strings and a chord to WAV, and write a tuning report.

    python render.py            # writes to ./output
"""

import csv
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from ks_string import FS, cents, chord, delay_length, estimate_f0, pluck_basic, pluck_tuned

GUITAR = {"E2": 82.41, "A2": 110.00, "D3": 146.83, "G3": 196.00, "B3": 246.94, "E4": 329.63,
          "A5": 880.0, "B6": 1975.53}


def to_wav(path, y):
    """Scale like MATLAB's soundsc, fade out the last 50 ms, write 16-bit WAV."""
    y = y / (np.max(np.abs(y)) + 1e-12)
    fade = int(0.05 * FS)
    y[-fade:] *= np.linspace(1, 0, fade)
    wavfile.write(path, FS, (y * 0.9 * 32767).astype(np.int16))


def main(out=Path("output")):
    out.mkdir(exist_ok=True)
    rng = np.random.default_rng(0)
    rows = []
    for name, f0 in GUITAR.items():
        basic, tuned = pluck_basic(f0, rng=rng), pluck_tuned(f0, rng=rng)
        to_wav(out / f"{name}_basic.wav", basic)
        to_wav(out / f"{name}_tuned.wav", tuned)
        fb, ft = estimate_f0(basic, f0), estimate_f0(tuned, f0)
        rows.append([name, f0, delay_length(f0)[0], round(fb, 2), round(cents(fb, f0), 2),
                     round(ft, 2), round(cents(ft, f0), 2)])
    to_wav(out / "chord_Amaj7.wav", chord(rng=rng))

    with open(out / "tuning_report.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["note", "target_hz", "delay_N", "basic_hz", "basic_cents",
                    "tuned_hz", "tuned_cents"])
        w.writerows(rows)

    print(f"{'note':<5}{'target':>9}{'basic':>10}{'cents':>8}{'tuned':>10}{'cents':>8}")
    for r in rows:
        print(f"{r[0]:<5}{r[1]:>9.2f}{r[3]:>10.2f}{r[4]:>8.2f}{r[5]:>10.2f}{r[6]:>8.2f}")
    print(f"\nWAV files and tuning_report.csv written to {out.resolve()}")


if __name__ == "__main__":
    main()
