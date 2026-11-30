"""Karplus-Strong plucked string model.

Python/NumPy port of the MATLAB scripts in ../matlab:
    ksBasic.m         -> pluck_basic
    ksTuned.m         -> pluck_tuned
    ksPickPosition.m  -> pick_position_filter + pluck_basic(excitation=...)
    ksChord.m         -> chord

The sample loops follow the MATLAB code line for line. The only change is
indexing: MATLAB counts from 1, Python from 0, so MATLAB's y(n) is y[n-1] here.
"""

import numpy as np

FS = 44_100  # sampling rate in Hz


def delay_length(f0, fs=FS):
    """Ideal delay length from f0 = fs / (N + 1/2), split into integer and fraction."""
    n_exact = fs / f0 - 0.5
    n = int(np.floor(n_exact))
    return n, n_exact - n


def noise_burst(n, rng=None):
    """White noise in [-1, 1], length n (MATLAB: 2*rand(N,1) - 1)."""
    rng = np.random.default_rng() if rng is None else rng
    return 2.0 * rng.random(n) - 1.0


def dynamics_filter(v, R=0.95):
    """One-pole lowpass: x[n] = (1 - R) v[n] + R x[n-1], with x[-1] = 0."""
    x = np.zeros(len(v))
    x[0] = (1 - R) * v[0]
    for n in range(1, len(v)):
        x[n] = (1 - R) * v[n] + R * x[n - 1]
    return x


def pick_position_filter(x, pick_pos, g=0.9):
    """Comb filter for pick position: x_pick[n] = x[n] - g x[n-P], P = round(pick_pos * N)."""
    N = len(x)
    P = int(round(pick_pos * N))
    x_pick = x.copy()
    for n in range(P, N):
        x_pick[n] = x[n] - g * x[n - P]
    return x_pick


def pluck_basic(f0, duration=2.0, R=0.95, rho=0.998, fs=FS, rng=None, excitation=None):
    """Basic Karplus-Strong: y[n] = x[n] + (rho/2)(y[n-N] + y[n-N-1]).

    The delay N is an integer, so the pitch lands on fs / (N + 1/2), not exactly f0.
    """
    M = int(round(duration * fs))
    N, _ = delay_length(f0, fs)
    x = dynamics_filter(noise_burst(N, rng), R) if excitation is None else excitation
    y = np.zeros(M)
    y[:min(N, M)] = x[:M]                       # prefill the delay line (cut if the note is shorter)
    if N < M:
        y[N] = (rho / 2) * (y[0] + 0.0)         # y[-1] = 0 (causal start)
    for n in range(N + 1, M):
        y[n] = (rho / 2) * (y[n - N] + y[n - N - 1])
    return y


def pluck_tuned(f0, duration=2.0, R=0.95, rho=0.998, fs=FS, rng=None):
    """Karplus-Strong with a first-order allpass in the loop for the fractional delay."""
    M = int(round(duration * fs))
    N, frac = delay_length(f0, fs)
    C = (1 - frac) / (1 + frac)                 # allpass coefficient
    x = dynamics_filter(noise_burst(N, rng), R)
    y = np.zeros(M)
    y[:min(N, M)] = x[:M]
    w1 = 0.0                                    # previous lowpass output
    if N < M:
        w = (rho / 2) * (y[0] + 0.0)
        y[N] = C * w + w1 - C * y[N - 1]
        w1 = w
    for n in range(N + 1, M):
        w = (rho / 2) * (y[n - N] + y[n - N - 1])
        y[n] = C * w + w1 - C * y[n - 1]
        w1 = w
    return y


def chord(root=220.0, semitones=(0, 4, 7, 11), duration=3.0, R=0.95, rho=0.998, fs=FS, rng=None):
    """Mix of tuned strings (default: major 7th), normalised to a peak of 1."""
    rng = np.random.default_rng() if rng is None else rng
    mix = sum(pluck_tuned(root * 2 ** (s / 12), duration, R, rho, fs, rng) for s in semitones)
    return mix / (np.max(np.abs(mix)) + np.finfo(float).eps)


def estimate_f0(y, f_expected, fs=FS, search_bw=None):
    """Frequency of the strongest spectral peak within +/- search_bw of f_expected.

    Same method as the MATLAB scripts (zero-padded FFT to the next power of 2),
    with parabolic interpolation between bins for sub-bin accuracy.

    The MATLAB scripts used a fixed 200 Hz window. Below about 200 Hz that window
    reaches 0 Hz and the second harmonic, so the default here is +/- 20% of f_expected.
    """
    if search_bw is None:
        search_bw = 0.2 * f_expected
    n_fft = 1 << int(np.ceil(np.log2(len(y))))
    mag = np.abs(np.fft.rfft(y, n_fft))
    freqs = np.fft.rfftfreq(n_fft, 1 / fs)
    idx = np.where((freqs >= max(0.0, f_expected - search_bw)) & (freqs <= f_expected + search_bw))[0]
    k = idx[np.argmax(mag[idx])]
    if k == 0 or k == len(mag) - 1:
        return k * fs / n_fft                   # no neighbours to interpolate with
    a, b, c = np.log(mag[k - 1:k + 2] + 1e-300)
    offset = 0.5 * (a - c) / (a - 2 * b + c)
    return (k + offset) * fs / n_fft


def cents(f, f_ref):
    """Pitch difference in cents (100 cents = 1 semitone)."""
    return 1200 * np.log2(f / f_ref)
