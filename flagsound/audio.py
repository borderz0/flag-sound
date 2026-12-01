import wave

import numpy as np

SR = 48000


def synth(freq, amp, harmonics=14, rolloff=0.85):
    freq = np.asarray(freq, float)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    out = np.zeros_like(freq)
    for n in range(1, harmonics + 1):
        ok = (freq * n) < SR / 2 - 500
        out += np.where(ok, np.sin(n * phase) / n ** rolloff, 0)
    return out * amp


def smooth(x, n):
    if n <= 1:
        return x
    pad = np.pad(x, (n, n), mode='edge')
    return np.convolve(pad, np.ones(n) / n, mode='same')[n:-n]


def beep(f0, dur, vol=0.35):
    t = np.arange(int(dur * SR)) / SR
    return vol * np.sin(2 * np.pi * f0 * t) * np.exp(-t * 9)


def flag_tone(heights, seconds, low=110, octaves=3.9):
    n = int(seconds * SR)
    y = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(heights)), heights)
    y = smooth(y, int(0.004 * SR))
    amp = np.ones(n)
    fd = int(0.015 * SR)
    amp[:fd] = np.linspace(0, 1, fd)
    amp[-fd:] = np.linspace(1, 0, fd)
    return synth(low * 2 ** (octaves * y), amp)


def write_wav(path, sig):
    sig = sig / (np.max(np.abs(sig)) + 1e-9) * 0.89
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.stack([pcm, pcm], 1).tobytes())
