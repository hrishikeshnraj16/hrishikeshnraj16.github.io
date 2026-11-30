"""Automated tests for the Karplus-Strong plucked string model.

Run with:  pytest -v
"""

import numpy as np
import pytest
from scipy.signal import lfilter

from ks_string import (FS, cents, chord, delay_length, dynamics_filter, estimate_f0,
                       noise_burst, pick_position_filter, pluck_basic, pluck_tuned)

# Standard guitar tuning, E2 to E4 (Hz)
GUITAR = {"E2": 82.41, "A2": 110.00, "D3": 146.83, "G3": 196.00, "B3": 246.94, "E4": 329.63}

TUNED_TOLERANCE_CENTS = 3.0   # well under what most listeners can hear (about 5 cents)


def rng(seed=0):
    return np.random.default_rng(seed)


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)))


def harmonic_level(y, f, fs=FS, bw=0.03):
    """Peak spectrum magnitude within +/- 3% of frequency f."""
    mag = np.abs(np.fft.rfft(y))
    freqs = np.fft.rfftfreq(len(y), 1 / fs)
    band = (freqs > f * (1 - bw)) & (freqs < f * (1 + bw))
    return mag[band].max()


# ---------------------------------------------------------------- basic output checks

@pytest.mark.parametrize("model", [pluck_basic, pluck_tuned])
@pytest.mark.parametrize("duration", [0.5, 1.0, 2.0])
def test_output_length_matches_duration(model, duration):
    y = model(440, duration=duration, rng=rng())
    assert len(y) == round(duration * FS)


@pytest.mark.parametrize("model", [pluck_basic, pluck_tuned])
@pytest.mark.parametrize("f0", list(GUITAR.values()) + [880, 2000])
def test_output_is_finite_and_never_clips(model, f0):
    y = model(f0, rng=rng())
    assert np.all(np.isfinite(y))
    assert np.max(np.abs(y)) <= 1.0


def test_same_seed_gives_identical_output():
    assert np.array_equal(pluck_tuned(440, rng=rng(7)), pluck_tuned(440, rng=rng(7)))


def test_different_seeds_give_different_plucks():
    assert not np.array_equal(pluck_tuned(440, rng=rng(1)), pluck_tuned(440, rng=rng(2)))


@pytest.mark.parametrize("model", [pluck_basic, pluck_tuned])
def test_note_shorter_than_delay_line_does_not_crash(model):
    # Regression test: 82 Hz needs a 534-sample delay line; ask for only 100 samples.
    y = model(82.41, duration=100 / FS, rng=rng())
    assert len(y) == 100 and np.all(np.isfinite(y))


# ---------------------------------------------------------------- reference cross-checks

def test_dynamics_filter_matches_scipy_reference():
    v = noise_burst(500, rng())
    expected = lfilter([1 - 0.95], [1, -0.95], v)
    assert np.allclose(dynamics_filter(v, R=0.95), expected, atol=1e-12)


@pytest.mark.parametrize("f0", [110, 440, 880])
def test_basic_loop_matches_scipy_reference_filter(f0):
    """The sample loop must equal the same recursion run as an IIR filter in SciPy."""
    rho, M = 0.998, FS
    N, _ = delay_length(f0)
    x = dynamics_filter(noise_burst(N, rng()))
    a = np.zeros(N + 2)
    a[0], a[N], a[N + 1] = 1.0, -rho / 2, -rho / 2
    expected = lfilter([1.0], a, np.concatenate([x, np.zeros(M - N)]))
    assert np.allclose(pluck_basic(f0, duration=1.0, rho=rho, excitation=x), expected, atol=1e-12)


# ---------------------------------------------------------------- tuning

@pytest.mark.parametrize("f0", [880, 2000])
def test_basic_pitch_lands_on_integer_delay_frequency(f0):
    """Known limitation: basic KS plays fs/(N + 1/2), not the requested f0."""
    N, _ = delay_length(f0)
    measured = estimate_f0(pluck_basic(f0, rng=rng()), f0)
    assert abs(cents(measured, FS / (N + 0.5))) < 1.0


@pytest.mark.parametrize("name,f0", list(GUITAR.items()) + [("A5", 880), ("2 kHz", 2000)])
def test_tuned_string_is_in_tune(name, f0):
    measured = estimate_f0(pluck_tuned(f0, rng=rng()), f0)
    assert abs(cents(measured, f0)) < TUNED_TOLERANCE_CENTS, f"{name}: {measured:.2f} Hz"


def test_allpass_fixes_the_high_pitch_tuning_error():
    """At 2 kHz the basic model is audibly sharp; the tuned model should fix it."""
    basic_err = abs(cents(estimate_f0(pluck_basic(2000, rng=rng()), 2000), 2000))
    tuned_err = abs(cents(estimate_f0(pluck_tuned(2000, rng=rng()), 2000), 2000))
    assert basic_err > 10 and tuned_err < TUNED_TOLERANCE_CENTS


def test_pitch_estimate_ignores_second_harmonic_on_low_notes():
    """Regression test: a fixed 200 Hz search window picked the wrong peak below about 200 Hz."""
    y = pluck_tuned(GUITAR["E2"], rng=rng())
    assert abs(cents(estimate_f0(y, GUITAR["E2"]), GUITAR["E2"])) < TUNED_TOLERANCE_CENTS


# ---------------------------------------------------------------- decay and timbre

@pytest.mark.parametrize("model", [pluck_basic, pluck_tuned])
def test_note_decays_steadily(model):
    y = model(440, duration=2.0, rng=rng())
    blocks = [rms(b) for b in np.array_split(y, 8)]           # 0.25 s blocks
    assert all(later < earlier for earlier, later in zip(blocks, blocks[1:]))
    assert blocks[-1] < 0.25 * blocks[0]                        # at least 12 dB quieter after 2 s


def test_higher_loss_factor_sustains_longer():
    short = pluck_basic(440, rho=0.99, rng=rng())
    long = pluck_basic(440, rho=0.999, rng=rng())
    assert rms(long[-FS // 4:]) > rms(short[-FS // 4:])


def test_pick_at_centre_removes_even_harmonics():
    """Plucking at the midpoint cancels every second harmonic; near the bridge it does not."""
    f0 = 880
    N, _ = delay_length(f0)
    f1 = FS / (N + 0.5)
    x = dynamics_filter(noise_burst(N, rng()))
    ratios = {}
    for pos in (0.05, 0.50):
        y = pluck_basic(f0, rho=0.9995, excitation=pick_position_filter(x, pos))
        ratios[pos] = harmonic_level(y, 2 * f1) / harmonic_level(y, f1)
    assert ratios[0.50] < 0.25 * ratios[0.05]


def test_pick_position_keeps_the_pitch():
    f0 = 880
    N, _ = delay_length(f0)
    x = dynamics_filter(noise_burst(N, rng()))
    y = pluck_basic(f0, excitation=pick_position_filter(x, 0.5))
    assert abs(cents(estimate_f0(y, f0), FS / (N + 0.5))) < 1.0


# ---------------------------------------------------------------- chord

def test_chord_is_normalised_to_full_scale():
    assert np.isclose(np.max(np.abs(chord(rng=rng()))), 1.0)


def test_chord_contains_all_four_notes_in_tune():
    y = chord(root=220, semitones=(0, 4, 7, 11), rng=rng())
    for s in (0, 4, 7, 11):
        f = 220 * 2 ** (s / 12)
        assert abs(cents(estimate_f0(y, f, search_bw=8), f)) < TUNED_TOLERANCE_CENTS
