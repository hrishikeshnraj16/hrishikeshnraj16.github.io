# Plucked string model, with automated tests

A Karplus-Strong plucked string model, ported from my original MATLAB scripts (in `matlab/`)
to Python/NumPy, with a pytest suite that checks the sound it makes: tuning, decay,
stability, timbre and edge cases.

## Run it

```bash
pip install -r requirements.txt
pytest -v              # 49 tests
python render.py       # WAV files for six guitar strings + a chord, and a tuning report
```

Tests run automatically with GitHub Actions on macOS and Linux whenever this folder changes
(`.github/workflows/ks-string-model-tests.yml` at the root of this repository).

## What is in it

| File | What it does |
|---|---|
| `ks_string/model.py` | The model: noise burst, dynamics filter, basic and allpass-tuned string, pick position, chord, pitch estimate |
| `tests/test_model.py` | 49 automated tests |
| `render.py` | Renders WAVs and writes `output/tuning_report.csv` |
| `matlab/` | The original MATLAB scripts this was ported from |

The sample loops follow the MATLAB code line for line. MATLAB counts from 1 and Python
from 0, so MATLAB's `y(n)` is `y[n-1]` here.

## What the tests check

- **Output:** correct length, no NaNs, never clips, same seed gives the same pluck.
- **Reference cross-check:** the hand-written sample loops give the same output as the
  same recursion run through SciPy's `lfilter`, to 1e-12.
- **Tuning:** every string from E2 to E4, plus 880 Hz and 2 kHz, is within 3 cents of
  its target with the allpass tuning. The basic model's known error (it can only play
  fs / (N + 1/2)) is checked too, so a change in that behaviour is noticed.
- **Decay and timbre:** notes fade steadily, a higher loss factor sustains longer, and
  plucking at the centre of the string removes the even harmonics without moving the pitch.
- **Chord:** normalised to full scale, with all four notes present and in tune.

## Bugs the tests found

Writing the tests exposed two problems in the original approach. Both are fixed, and each
now has a regression test.

1. **A note shorter than the delay line crashed.** A low E (82 Hz) needs a 534-sample
   delay line. Asking for a shorter note failed when the delay line was copied into the
   output. In MATLAB the same line silently makes the output longer than requested.
2. **Wrong pitch reading on low notes.** The MATLAB analysis looked for the fundamental
   within a fixed ±200 Hz window. Below about 200 Hz that window reaches 0 Hz and the
   second harmonic, so it could pick the wrong peak. The window is now ±20% of the
   target frequency.

To check the suite can actually catch problems, I broke the model on purpose twice:
removing the allpass tuning (7 tests failed) and shifting one delay tap by two samples
(6 tests failed).

## Tuning results

From `python render.py` (cents = hundredths of a semitone; about 5 cents is audible):

| Note | Target (Hz) | Basic (Hz) | Basic error | Tuned (Hz) | Tuned error |
|---|---|---|---|---|---|
| E2 | 82.41 | 82.52 | +2.3 c | 82.40 | -0.1 c |
| A2 | 110.00 | 110.13 | +2.0 c | 109.99 | -0.1 c |
| D3 | 146.83 | 147.23 | +4.8 c | 146.84 | +0.1 c |
| G3 | 196.00 | 196.43 | +3.8 c | 196.00 | 0.0 c |
| B3 | 246.94 | 247.07 | +0.9 c | 246.94 | 0.0 c |
| E4 | 329.63 | 330.33 | +3.7 c | 329.63 | 0.0 c |
| A5 | 880.00 | 890.91 | +21.3 c | 879.99 | 0.0 c |
| B6 | 1975.53 | 2051.14 | +65.0 c | 1975.36 | -0.2 c |

The basic model drifts sharp as the pitch rises (65 cents at B6, more than half a
semitone). The allpass keeps every note within 0.2 cents.
