%-------------------------------------------------------------------------
% Karplus-Strong, basic
%
% Karplus-Strong Algorithm (Basic Plucked String Model)
%
% This script implements the basic Karplus-Strong algorithm.
%  
% Hrishikesh N Raj, 15/02/2026
%------------------------------------------------------------------------- 


% Clearing variables and workspace
close all;
clear;
clc;



% Karplus-Strong basic wavetable :
%
% Basic wavetable loop :
%   y[n] = x[n] + y[n - N]
%
% KS adds damping/decay via a 2-point averaging lowpass inside the loop:
%   y[n] = x[n] + (rho/2) * ( y[n - N] + y[n - N - 1] )
%
% Only the first N samples of x[n] are non-zero (noise burst), after that x[n]=0
%
% The quasi-period is (N + 1/2) samples, so:
%   f0 ≈ Fs / (N + 1/2)
%
% Dynamics pre-filter :
%   x[n] = (1 - R)*v[n] + R*x[n - 1]
% where v[n] is white noise in [-1, 1]



% Setting the parameters
Fs    = 44.1e3;          % sampling rate in Hz
T_dur = 2;               % duration in seconds
f0    = 880;             % desired fundamental (Hz)

R     = 0.95;            % dynamics parameter 
rho   = 0.998;           % loss factor (we select a value between 0 and 1)





% Derived quantities
M = round(T_dur * Fs);                 % duration in samples (output length)
N = floor((Fs / f0) - 0.5);            % truncated delay length from f0 = Fs/(N+1/2)


% RNG seed to ensure both basic and modified KS use the
% same excitation signal for fair comparison.
% This is only for testing/comparison purposes.


% rng(0);                              % Comment out to restore natural randomness

 
% Vector initialisation
v = 2 * rand(N,1) - 1;                 % white noise burst in [-1, 1]
x = zeros(N,1);                        % output of dynamics filter (length N)
y = zeros(M,1);                        % KS output (length M)



% Pre-filter (Dynamics Filter)
%
% Difference equation:
%   x[n] = (1 - R)*v[n] + R*x[n-1]

% Causality consideration:
% The filter depends on the previous output sample x[n-1].
% For the first sample (n = 0 in DSP notation, n = 1 in MATLAB),
% x[-1] does not exist. To ensure a causal implementation,
% we assume x[-1] = 0 
%
% In MATLAB indexing, this corresponds to:
%   x(1) = (1 - R)*v(1)

x(1) = (1 - R) * v(1);

for n = 2:N
    
    x(n) = (1 - R) * v(n) + R * x(n-1);
    
end



% Main Karplus-Strong algorithm
%
% y[n] = x[n] + (rho/2) * ( y[n-N] + y[n-N-1] )
%
% Only first N samples of x exist; after that x[n] = 0.
% We prefill the delay line by copying x into the first N samples of y.

y(1:N) = x;                     % Prefill stage



% Special causal case at n = N+1 (MATLAB indexing)
% This corresponds to n = N in zero-based DSP notation.
%
% From the KS equation:
%   y[N] = (rho/2) * ( y[0] + y[-1] )
%
% The term y[-1] does not exist (non-causal).
% In MATLAB indexing this would correspond to y(0),
% which is invalid. Therefore we assume y[-1] = 0
% (zero initial condition) to maintain causality.

if (N+1) <= M
    
    y(N+1) = (rho/2) * ( y(1) + 0 );
    
end



% Full recursion for n > N
for n = N+2:M
    
    y(n) = (rho/2) * ( y(n-N) + y(n-N-1) );
    
end


% Sound playback
soundsc(y, Fs);

% -------------------------------------------------------------------------
% Audio Observations :
%
% At 880 Hz, the note sounds realistic and decays naturally, but is
% slightly sharp due to integer delay quantisation.
%
% At a higher frequency (say 2000 Hz), the tuning error becomes more
% noticeable. The pitch sounds clearly sharper than intended because the
% delay length N must be an integer.
% -------------------------------------------------------------------------



% Plotting and analysis
t = (0:M-1).' / Fs;                     % time axis in seconds



% Spectrum (0 to Nyquist)

FFTlen   = 2^nextpow2(M);        % FFT length (next power of 2)
Y_fft    = fft(y, FFTlen);       % FFT of output signal

freqAxis = (0:FFTlen-1).' * (Fs / FFTlen);   % Frequency axis (Hz)

nyqIndex = floor(FFTlen/2) + 1;  % Index corresponding to Nyquist
freqHalf = freqAxis(1:nyqIndex); % Frequency range 0 to Nyquist

magnitude     = abs(Y_fft(1:nyqIndex));      
magnitude_dB  = 20 * log10(magnitude + eps);


% Figure 1: full waveform - full spectrum
figure;
subplot(2,1,1);
plot(t, y);
grid on;
xlabel('Time (s)');
ylabel('Amplitude');
title('Output waveform y[n]');

subplot(2,1,2);
plot(freqHalf, magnitude_dB);
grid on;
xlabel('Frequency (Hz)');
ylabel('Magnitude (dB)');
title('Magnitude spectrum (0 to Nyquist)');
xlim([0, Fs/2]);

hold on;
xline(f0, '--');    % vertical dashed line at desired f0
hold off;


% Estimating peak near f0 for verification
searchBW = 200;   % Hz window around desired f0

idxRange = find(freqHalf >= max(0, f0 - searchBW) & ...
                freqHalf <= (f0 + searchBW));

[~, peakIndex] = max(magnitude(idxRange));
f_est = freqHalf(idxRange(peakIndex));

% Figure 2: zoomed waveform 
figure;

% Using implied f0 for a clean "few cycles" zoom
f0_actual = Fs / (N + 0.5);
nCycles    = 6;
t_zoom_max = nCycles / f0_actual;

subplot(2,1,1);
plot(t, y);
grid on;
xlabel('Time (s)');
ylabel('Amplitude');
title('Waveform (zoom: first few cycles)');
xlim([0, t_zoom_max]);

subplot(2,1,2);
plot(freqHalf, magnitude_dB);
grid on;
xlabel('Frequency (Hz)');
ylabel('Magnitude (dB)');
title('Spectrum (zoom around f0)');
xlim([max(0, f0 - 200) (f0 + 200)]);
hold on;
xline(f0, '--');    % vertical dashed line at desired f0
hold off;


% -------------------------------------------------------------------------
% Figure 1 Observations:
%
% Waveform (full duration):
% The signal clearly shows a decaying amplitude envelope, which confirms
% that rho < 1 is causing gradual energy loss in the feedback loop.
% The decay appears smooth and natural, similar to a real plucked string.
% The waveform also becomes smoother over time, showing that higher
% frequency components are attenuated faster due to the averaging filter.
%
% Spectrum (0 to Nyquist):
% A clear harmonic structure is visible, confirming that the signal is
% quasi-periodic. The dominant peak appears near ~891 Hz rather than
% exactly 880 Hz. This is expected because N must be an integer, so the
% fundamental frequency is quantised according to:
%       f0_actual = Fs / (N + 1/2)
% For Fs = 44100 Hz and N = 49, this gives approximately 890.9 Hz,
% which matches the observed spectral peak.
% -------------------------------------------------------------------------

% -------------------------------------------------------------------------
% Figure 2 Observations:
%
% Zoomed waveform:
% The spacing between peaks confirms the periodic nature of the signal.
% Each cycle looks similar but not identical, demonstrating quasi-periodic
% behaviour due to the continuous low-pass filtering in the feedback loop.
%
% Zoomed spectrum:
% The dominant spectral peak aligns closely with the implied fundamental
% frequency (~891 Hz). The peak is sharp and well-defined, indicating
% stable oscillation. The slight shift from the desired 880 Hz further
% confirms the frequency quantisation effect caused by the integer delay N.
% -------------------------------------------------------------------------