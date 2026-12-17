#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SDUpunk: original procedural film scores for Shandong University campuses.
Film A: QINGDAO — 向海而书 / A CAMPUS BY THE SEA
Film B: JINAN  — 钟鸣泉城 / THE BELL OF JINAN
All sound is synthesised in this file (numpy/scipy); no samples or external assets.
96 BPM, 4/4, 72 beats = 45.000 s = exactly 2,160,000 samples @ 48 kHz.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d

SR = 48000
BPM = 96.0
BEAT = 60.0 / BPM
BAR = 4.0 * BEAT
SPB = 30000
N = 2160000
DUR = 45.0
FPS = 24
SEED = 20261216
HERE = Path(__file__).resolve().parent
OUT_WAV = HERE / "score.wav"


def mtof(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)



# =============================================================================
# 1. Small DSP toolbox
# =============================================================================

def db(x):
    return 20.0 * np.log10(np.maximum(np.asarray(x, dtype=float), 1e-15))


def rms(x):
    x = np.asarray(x)
    return float(np.sqrt(np.mean(np.square(x.astype(np.float64)))))


def peak(x):
    return float(np.max(np.abs(x)))


def lpf(x, fc, order=2):
    sos = signal.butter(order, min(fc, SR * 0.49), btype="lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def hpf(x, fc, order=2):
    sos = signal.butter(order, fc, btype="highpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bpf(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, min(hi, SR * 0.49)], btype="bandpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def fade_env(n, attack, release):
    """Raised-cosine attack/release gain envelope of n samples."""
    env = np.ones(n, dtype=np.float64)
    a = min(n, max(0, int(round(attack * SR))))
    r = min(n, max(0, int(round(release * SR))))
    if a > 0:
        env[:a] *= np.sin(np.linspace(0.0, np.pi / 2.0, a)) ** 2
    if r > 0:
        env[n - r:] *= np.cos(np.linspace(0.0, np.pi / 2.0, r)) ** 2
    return env


def norm_peak(x, p=0.98):
    m = peak(x)
    return x * (p / m) if m > 1e-12 else x


def norm_rms(x, target_db=-20.0):
    r = rms(x)
    return x * (10.0 ** (target_db / 20.0) / r) if r > 1e-15 else x


def automation(points, smooth_s=0.0):
    """Piecewise linear automation over the whole 94-beat timeline (points in beats)."""
    xb = np.arange(N, dtype=np.float64) / SPB
    xs = np.array([p[0] for p in points], dtype=float)
    ys = np.array([p[1] for p in points], dtype=float)
    v = np.interp(xb, xs, ys)
    if smooth_s > 0:
        w = int(smooth_s * SR) | 1
        ker = np.hanning(w)
        ker /= ker.sum()
        v = np.convolve(v, ker, mode="same")
    return v


def place(buf, beat, sig, gain=1.0, pan=0.0):
    """Add a mono or stereo signal into a stereo buffer at beat position.
    pan in [-1, 1]; equal-power for mono, balance for stereo."""
    i = int(round(beat * SPB))
    if i >= N:
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    m = min(len(sig), N - i)
    if m <= 0:
        return
    s = sig[:m]
    if s.ndim == 1:
        ang = (pan + 1.0) * np.pi / 4.0
        buf[i:i + m, 0] += s * (np.cos(ang) * gain)
        buf[i:i + m, 1] += s * (np.sin(ang) * gain)
    else:
        if pan != 0.0:
            ang = (pan + 1.0) * np.pi / 4.0
            bl = min(1.0, np.cos(ang) * math.sqrt(2.0))
            br = min(1.0, np.sin(ang) * math.sqrt(2.0))
            s = np.stack([s[:, 0] * bl, s[:, 1] * br], axis=1)
        buf[i:i + m] += s * gain


# =============================================================================
# 2. Instruments
# =============================================================================

def pad_chord(notes, dur, seed, attack=0.14, release=0.35):
    """Detuned 4-voice-per-note sawtooth ensemble, wide stereo.  Returns (n,2)."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    L = np.zeros(n)
    R = np.zeros(n)
    dets = (-8.0, -2.5, 2.5, 8.0)
    pans = (-0.82, -0.27, 0.27, 0.82)
    for m in notes:
        f = float(mtof(m))
        for d, p in zip(dets, pans):
            ph = rng.uniform(0.0, 2.0 * np.pi)
            s = signal.sawtooth(2.0 * np.pi * f * (2.0 ** (d / 1200.0)) * t + ph)
            rate = rng.uniform(0.04, 0.15)
            dep = rng.uniform(0.03, 0.085)
            s *= 1.0 + dep * np.sin(2.0 * np.pi * rate * t + rng.uniform(0, 2 * np.pi))
            ang = (p + 1.0) * np.pi / 4.0
            L += s * np.cos(ang)
            R += s * np.sin(ang)
    sig = np.stack([L, R], axis=1) / np.sqrt(len(notes) * len(dets))
    sig *= fade_env(n, attack, release)[:, None]
    return sig


def intro_drone(notes, dur, seed, attack=2.6, release=0.45):
    """Dark, slowly opening drone for the intro (low-passed saw ensemble)."""
    sig = pad_chord(notes, dur, seed, attack=attack, release=release)
    sig = lpf(sig, 820, 2)
    sig = hpf(sig, 40, 2)
    n = len(sig)
    t = np.arange(n) / SR
    sig *= (1.0 + 0.10 * np.sin(2 * np.pi * 0.21 * t + 0.4))[:, None]
    return sig


def halo_chord(notes, dur, seed, attack=0.45, release=0.9):
    """Sparse high sine-triangle halo, two detuned voices per note."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    L = np.zeros(n)
    R = np.zeros(n)
    for m in notes:
        f = float(mtof(m))
        for det, p in ((-4.0, -0.62), (4.0, 0.62)):
            ph = rng.uniform(0, 2 * np.pi)
            w = 2 * np.pi * f * (2.0 ** (det / 1200.0)) * t + ph
            s = np.sin(w) + 0.16 * np.sin(2 * w + 0.3) + 0.045 * np.sin(3 * w + 0.7)
            s *= 0.86 + 0.14 * np.sin(2 * np.pi * rng.uniform(0.07, 0.17) * t + rng.uniform(0, 6.28))
            ang = (p + 1.0) * np.pi / 4.0
            L += s * np.cos(ang)
            R += s * np.sin(ang)
    sig = np.stack([L, R], axis=1) / np.sqrt(max(1, len(notes)) * 2.0)
    sig *= fade_env(n, attack, release)[:, None]
    return sig


def vowel_chord(notes, dur, seed, attack=0.55, release=0.9):
    """Soft 'aah' formant choir pad built from detuned saws + three formants."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    L = np.zeros(n)
    R = np.zeros(n)
    for m in notes:
        f = float(mtof(m))
        for det, p in ((-5.0, -0.45), (5.0, 0.45)):
            ph = rng.uniform(0, 2 * np.pi)
            w = 2 * np.pi * f * (2.0 ** (det / 1200.0)) * t + ph
            w += 0.22 * np.sin(2 * np.pi * 4.9 * t + rng.uniform(0, 6.28))  # gentle vibrato
            s = signal.sawtooth(w)
            ang = (p + 1.0) * np.pi / 4.0
            L += s * np.cos(ang)
            R += s * np.sin(ang)
    x = np.stack([L, R], axis=1) / np.sqrt(max(1, len(notes)) * 2.0)
    out = np.zeros_like(x)
    # vowel-like formants (warm "ah/aw" hybrid)
    for fc, bw, wgt in ((380.0, 0.22, 1.0), (860.0, 0.24, 0.55), (2400.0, 0.30, 0.18)):
        sos = signal.butter(2, [fc * (1 - bw), fc * (1 + bw)], btype="bandpass", fs=SR, output="sos")
        f = signal.sosfilt(sos, x, axis=0)
        out += f * wgt
    out = np.tanh(out * 1.2) / 1.2
    # RMS-normalise so the gain staging below is repeatable
    r = np.sqrt(np.mean(out ** 2)) + 1e-12
    out = out / r * 0.12
    out *= fade_env(n, attack, release)[:, None]
    return out


def chorus_stereo(x, rate=0.21, depth_ms=2.4, delay_ms=14.0, mix=0.35):
    """Simple stereo chorus (LFO modulated short delay), wet 35%."""
    n = len(x)
    t = np.arange(n, dtype=np.float64) / SR
    idx = np.arange(n, dtype=np.float64)
    out = x * (1.0 - mix * 0.55)
    for ch in (0, 1):
        lfo = np.sin(2 * np.pi * rate * t + ch * 2.1)
        d = (delay_ms + depth_ms * lfo) * SR / 1000.0
        y = np.interp(idx - d, idx, x[:, ch], left=0.0, right=0.0)
        out[:, ch] += mix * y
    return out


def make_kick(heavy=0.0, seed=11, dur=0.62):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f0 = 126.0 - 20.0 * heavy
    f1 = 44.0
    f = f1 + (f0 - f1) * np.exp(-t / (0.030 + 0.012 * heavy))
    phase = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(phase) * np.exp(-t / (0.115 + 0.065 * heavy))
    body *= (1.0 - np.exp(-t / 0.0015))
    rng = np.random.default_rng(seed)
    click = np.zeros(n)
    nc = int(0.016 * SR)
    click[:nc] = hpf(rng.standard_normal(nc), 1300.0) * np.exp(-np.arange(nc) / (0.0028 * SR))
    click *= 0.11
    sig = np.tanh(1.45 * (body + click)) / 1.45
    sig *= fade_env(n, 0.0, 0.06)
    sig = norm_peak(lpf(sig, 7200.0, 2), 0.985)
    return sig


def make_heartbeat(seed=12):
    n = int(0.42 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = 46.0 + 16.0 * np.exp(-t / 0.045)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.105)
    body += 0.25 * np.sin(2 * np.pi * 2.0 * np.cumsum(f) / SR) * np.exp(-t / 0.05)
    body *= (1.0 - np.exp(-t / 0.004))
    body = lpf(body, 240.0, 2)
    rng = np.random.default_rng(seed)
    thud = lpf(rng.standard_normal(n) * np.exp(-t / 0.035), 180.0, 2) * 0.35
    sig = norm_peak(body + thud, 0.95) * fade_env(n, 0.0, 0.06)
    return sig


def _clap_core(seed, n, dur_tail, burst_gain=0.75, body_gain=0.35, tone=185.0):
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2))
    for ch in (0, 1):
        w = rng.standard_normal(n)
        env = np.exp(-t / dur_tail)
        for d in (0.0, 0.0105, 0.0225):
            k = int(d * SR)
            env[k:] += burst_gain * np.exp(-(t[k:] - d) / 0.0065)
        w = bpf(w, 850.0, 4800.0, 2)
        out[:, ch] = w * env
    out *= 0.55
    tone_f = tone * (1.0 + 0.25 * np.exp(-t / 0.018))
    b = np.sin(2 * np.pi * np.cumsum(tone_f) / SR) * np.exp(-t / 0.055) * body_gain
    out[:, 0] += b
    out[:, 1] += b
    out = lpf(out, 6800.0, 2)
    out = hpf(out, 130.0, 2)
    out *= fade_env(n, 0.0, 0.05)[:, None]
    return norm_peak(out, 0.97)


def make_clap(seed=21):
    return _clap_core(seed, int(0.42 * SR), 0.135, 0.78, 0.22, 180.0)


def make_snare(seed=22):
    x = _clap_core(seed, int(0.50 * SR), 0.20, 0.65, 0.55, 172.0)
    rng = np.random.default_rng(seed + 1)
    t = np.arange(len(x)) / SR
    snap = bpf(rng.standard_normal(len(x)), 1500, 3800, 2) * np.exp(-t / 0.06) * 0.12
    x[:, 0] += snap
    x[:, 1] -= snap * 0.7
    return norm_peak(hpf(lpf(x, 7000.0, 2), 120.0, 2), 0.97)


def make_snare_roll(seed=23):
    return _clap_core(seed, int(0.20 * SR), 0.065, 0.5, 0.12, 195.0)


def make_hat(seed=31, open_=False):
    rng = np.random.default_rng(seed)
    if open_:
        dur, tau = 0.42, 0.115
        lo, hi = 5200.0, 11500.0
    else:
        dur, tau = 0.11, 0.024
        lo, hi = 6200.0, 12300.0
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    x = rng.standard_normal((n, 2))
    x = bpf(x, lo, hi, 2)
    env = np.exp(-t / tau) * (1.0 - np.exp(-t / 0.0015))
    x *= env[:, None]
    x *= fade_env(n, 0.0, 0.03)[:, None]
    return norm_peak(x, 0.97)


def make_shaker(seed=41):
    rng = np.random.default_rng(seed)
    n = int(0.16 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    x = rng.standard_normal((n, 2))
    x = bpf(x, 3200.0, 8200.0, 2)
    env = (1.0 - np.exp(-t / 0.018)) * np.exp(-t / 0.045)
    x *= env[:, None] * fade_env(n, 0.0, 0.02)[:, None]
    x = lpf(x, 9000.0, 1)
    return norm_peak(x, 0.95)


def make_rim(seed=42):
    """Dry, small rim click / finger-snap-ish tick for airy sections."""
    rng = np.random.default_rng(seed)
    n = int(0.12 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    w = bpf(rng.standard_normal(n), 1700.0, 4200.0, 2) * np.exp(-t / 0.017)
    tone = np.sin(2 * np.pi * 720.0 * t) * np.exp(-t / 0.012)
    sig = norm_peak(w * 0.8 + tone * 0.35, 0.9)
    sig *= fade_env(n, 0.0, 0.02)
    return sig


def water_drop(freq, seed=51, dur=0.9):
    """A soft upward water droplet / tiny glass mallet."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    chirp = 0.82 + 0.18 * (1.0 - np.exp(-t / 0.028))
    ph = 2 * np.pi * np.cumsum(freq * chirp) / SR
    s = np.sin(ph) * np.exp(-t / (dur * 0.30))
    s += 0.28 * np.sin(2.01 * ph + 0.4) * np.exp(-t / (dur * 0.13))
    s += 0.12 * np.sin(3.02 * ph + 1.1) * np.exp(-t / (dur * 0.06))
    na = int(0.025 * SR)
    splash = hpf(rng.standard_normal(na), 2500.0) * np.exp(-np.arange(na) / (0.006 * SR))
    s[:na] += splash * 0.08
    s *= (1 - np.exp(-t / 0.004))
    s *= fade_env(n, 0.0, 0.05)
    return norm_peak(s, 0.9)


def pluck(freq, vel=1.0, dur=1.0, bright=0.80, decay=0.36, seed=0, bend=False, vib=False):
    """Additive plucked-string / glass-mallet hybrid (deterministic)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + int(freq * 7) % 10007)
    K = int(min(26, max(3, 8000.0 / max(freq, 30.0))))
    sig = np.zeros(n)
    if bend or vib:
        cents = 14.0 * np.exp(-t / 0.055) if bend else np.zeros(n)
        if vib:
            cents = cents + 4.0 * np.clip((t - 0.16) / 0.2, 0, 1) * np.sin(2 * np.pi * 5.2 * t)
        fmul = 2.0 ** (cents / 1200.0)
        phase = 2 * np.pi * np.cumsum(freq * fmul) / SR
    else:
        phase = 2 * np.pi * freq * t
    for k in range(1, K + 1):
        amp = (bright ** (k - 1)) / (k ** 1.05)
        tau = decay / (1.0 + 0.33 * (k - 1))
        sig += amp * np.sin(k * phase + rng.uniform(0, 2 * np.pi)) * np.exp(-t / tau)
    sig *= (1.0 - np.exp(-t / 0.002))
    na = int(0.012 * SR)
    sig[:na] += bpf(rng.standard_normal(na), 1500.0, 5200.0, 2) * np.exp(-np.arange(na) / (0.003 * SR)) * 0.05
    sig *= fade_env(n, 0.0, 0.06)
    sig = norm_peak(sig, 0.95)
    return sig * vel


def fm_bell(freq, vel=1.0, dur=1.8, bright=0.5, decay=0.75, seed=0):
    """Warm FM glass bell with two inharmonic glockenspiel modes."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + int(freq * 3) % 9973)
    idx = (0.25 + 2.0 * bright) * np.exp(-t / (0.055 + 0.075 * bright)) * (1 + 0.12 * bright)
    mod = np.sin(2 * np.pi * freq * 3.0 * t + rng.uniform(0, 0.5))
    car = np.sin(2 * np.pi * freq * t + idx * mod)
    body = np.sin(2 * np.pi * freq * t + rng.uniform(0, 1.0))
    sig = 0.64 * car + 0.36 * body
    sig += 0.13 * np.sin(2 * np.pi * freq * 2.756 * t + rng.uniform(0, 6.28)) * np.exp(-t / (0.11 * (decay ** 0.5)))
    sig += 0.035 * np.sin(2 * np.pi * freq * 5.404 * t + rng.uniform(0, 6.28)) * np.exp(-t / 0.055)
    env = (1.0 - np.exp(-t / 0.0035)) * np.exp(-t / decay)
    sig *= env
    sig = lpf(sig, 9000.0, 2)
    sig *= fade_env(n, 0.0, min(0.08, dur * 0.2))
    sig = norm_peak(sig, 0.96)
    return sig * vel


def glass_lead(freq, dur_s, vel=1.0, seed=0):
    """Soft, singing glass/sine lead with a hint of vibrato."""
    n = int(max(0.25, dur_s + 0.18) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    vib = 1.0 + 0.0018 * np.clip((t - 0.15) / 0.25, 0.0, 1.0) * np.sin(2 * np.pi * 5.0 * t + rng.uniform(0, 6.28))
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR + rng.uniform(0, 6.28)
    sig = np.sin(ph) + 0.16 * np.sin(2 * ph + 0.3) + 0.055 * np.sin(3 * ph + 0.8) + 0.02 * np.sin(4 * ph)
    env = fade_env(n, 0.035, 0.16)
    env *= 0.82 + 0.18 * np.exp(-t / 0.35)
    sig *= env
    sig = lpf(sig, 4200.0, 2)
    sig = hpf(sig, 120.0, 2)
    return norm_peak(sig, 0.92) * vel


def xiao_note(freq, dur_s, vel=1.0, seed=0):
    """Breathy bamboo-flute-like sine lead (Chinese colour for the East Gate shot)."""
    n = int((dur_s + 0.16) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    cents = -22.0 * np.exp(-t / 0.07)
    cents += 8.0 * np.clip((t - 0.18) / 0.3, 0, 1) * np.sin(2 * np.pi * 4.7 * t + 0.5)
    ph = 2 * np.pi * np.cumsum(freq * 2.0 ** (cents / 1200.0)) / SR
    sig = 0.85 * np.sin(ph) + 0.22 * np.sin(2 * ph + 0.4) + 0.10 * np.sin(3 * ph + 0.9) + 0.035 * np.sin(4 * ph)
    breath = bpf(rng.standard_normal(n), max(500.0, freq * 1.5), min(7000.0, freq * 4.5), 2)
    b_env = (1 - np.exp(-t / 0.045)) * np.exp(-t / max(0.3, dur_s * 1.2)) * 0.055
    sig = sig + breath * b_env
    env = fade_env(n, 0.065, 0.16)
    env *= 0.86 + 0.14 * np.exp(-t / 0.5)
    sig *= env
    sig = lpf(sig, 4200.0, 2)
    sig = hpf(sig, 120.0, 2)
    return norm_peak(sig, 0.92) * vel


def sub_note(freq, dur_s, attack=0.025, release=0.12):
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    s = np.sin(2 * np.pi * freq * t) + 0.22 * np.sin(4 * np.pi * freq * t + 0.2)
    s = np.tanh(1.35 * s) / 1.35
    s *= fade_env(n, attack, release)
    return norm_peak(s, 0.96)


def bass_pulse_note(freq, dur_s, vel=1.0):
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    w = 2 * np.pi * freq * t
    s = (0.80 * np.sin(w) + 0.33 * np.sin(2 * w + 0.3) + 0.19 * np.sin(3 * w + 0.6)
         + 0.11 * np.sin(4 * w + 0.1) + 0.07 * np.sin(5 * w + 0.9) + 0.045 * np.sin(6 * w + 0.2))
    env = 0.70 + 0.30 * np.exp(-t / 0.14)
    a = int(0.004 * SR)
    env[:a] *= np.linspace(0.0, 1.0, a) ** 2
    env *= fade_env(n, 0.0, min(0.05, dur_s * 0.45))
    s = np.tanh(1.25 * s) * env
    s = hpf(lpf(s, 520.0, 2), 42.0, 2)
    return norm_peak(s, 0.95) * vel


def impact_boom(freq, dur=2.2, decay=0.55):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = freq * (1.0 + 0.55 * np.exp(-t / 0.055))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / decay) + 0.3 * np.sin(2 * ph) * np.exp(-t / (decay * 0.55))
    s *= 1 - np.exp(-t / 0.003)
    s = np.tanh(1.3 * s) / 1.3
    s = lpf(s, 240.0, 2)
    s *= fade_env(n, 0.0, 0.25)
    return norm_peak(s, 0.95)


def crash_noise(seed=71, dur=3.0, decay=0.75, bright=0.65, pre_attack=0.004):
    """Stereo soft cymbal-ish air crash (band-limited noise, no harsh top)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((n, 2))
    lo = bpf(x, 1100.0, 4200.0, 2) * 0.9
    hi = bpf(x, 3600.0, 8200.0, 2) * (0.55 + 0.35 * bright)
    x = lo + hi
    env = (1 - np.exp(-t / pre_attack)) * np.exp(-t / decay)
    env *= 0.55 + 0.45 * np.exp(-t / (decay * 0.35))
    x *= env[:, None]
    x = hpf(x, 700.0, 2)
    x *= fade_env(n, 0.0, 0.35)[:, None]
    return norm_peak(x, 0.95)


def braam(root_hz, notes, dur=2.2, seed=81, cutoff=620.0):
    """Braam-lite: low detuned saw stack with a slow filter opening, soft saturation."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    L = np.zeros(n)
    R = np.zeros(n)
    for i, m in enumerate(notes):
        f = float(mtof(m))
        for det, p in ((-6.0, -0.55), (0.0, 0.0), (6.0, 0.55)):
            w = 2 * np.pi * f * (2.0 ** (det / 1200.0)) * t + rng.uniform(0, 6.28)
            s = signal.sawtooth(w)
            ang = (p + 1) * np.pi / 4.0
            L += s * np.cos(ang) * (0.8 if i == 0 else 0.5)
            R += s * np.sin(ang) * (0.8 if i == 0 else 0.5)
    x = np.stack([L, R], axis=1) / np.sqrt(len(notes) * 3.0)
    x = lpf(x, cutoff, 2)
    env = (1 - np.exp(-t / 0.02)) * np.exp(-t / 0.6) * (0.45 + 0.55 * np.exp(-t / 1.2))
    x *= env[:, None]
    x = np.tanh(1.4 * x) / 1.4
    x *= fade_env(n, 0.0, 0.3)[:, None]
    x = hpf(x, 45.0, 2)
    return norm_peak(x, 0.95)


def sweep_noise(dur_s, f0, f1, seed=91, curve=2.0, q=1.6, bands=7, tail_fade=0.03,
                stereo=True):
    """Noise whose band centre travels exponentially from f0 to f1 (riser / whoosh)."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    centers = np.geomspace(f0, f1, bands)
    fpos = np.log(f0) + (np.log(f1) - np.log(f0)) * (t / max(dur_s, 1e-6))
    base = rng.standard_normal((n, 2)) if stereo else rng.standard_normal(n)
    out = np.zeros((n, 2)) if stereo else np.zeros(n)
    sigma = 0.42 * (np.log(f1) - np.log(f0) + 0.35) / max(2, bands - 1) + 0.12
    for c in centers:
        lo, hi = c / (1 + 0.5 / q), c * (1 + 0.5 / q)
        lo = max(40.0, lo)
        hi = min(hi, SR * 0.45)
        fil = signal.sosfilt(signal.butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos"), base, axis=0)
        w = np.exp(-0.5 * ((np.log(c) - fpos) / sigma) ** 2)
        if stereo:
            out += fil * w[:, None]
        else:
            out += fil * w
    out = norm_peak(out, 0.95)
    env = (t / max(dur_s, 1e-6)) ** curve
    env *= fade_env(n, 0.0, tail_fade)
    out *= env[:, None] if stereo else env
    return out


def sparkle_grain(freq, dur=0.35, seed=0):
    """Tiny high glass grain for random glitter."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    s = (np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * freq * 2.756 * t + rng.uniform(0, 6))
         + 0.1 * np.sin(2 * np.pi * freq * 4.0 * t + rng.uniform(0, 6)))
    s *= np.exp(-t / (dur * 0.22)) * (1 - np.exp(-t / 0.002))
    s *= fade_env(n, 0.0, 0.04)
    s = hpf(s, 1200.0, 2)
    return norm_peak(s, 0.85)



def make_hall_ir(rt60=3.3, length=4.2, hp=200.0, lp=6200.0, seed=771):
    """Synthesised stereo hall impulse response (frequency-dependent decay)."""
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((n, 2))
    lo = bpf(noise, hp, 650.0, 2)
    mid = bpf(noise, 650.0, 2400.0, 2)
    hi = bpf(noise, 2400.0, lp, 2)
    k = math.log(1000.0)
    ir = (lo * np.exp(-t * k / (rt60 * 1.15))[:, None] +
          mid * np.exp(-t * k / rt60)[:, None] * 0.92 +
          hi * np.exp(-t * k / (rt60 * 0.55))[:, None] * 0.62)
    ir *= (1.0 - np.exp(-t / 0.028))[:, None]        # diffuse build-up, no slap
    ir *= fade_env(n, 0.0, 0.3)[:, None]
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    return ir


def make_plate_ir(rt60=1.15, length=1.7, hp=260.0, lp=8500.0, seed=772):
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((n, 2))
    lo = bpf(noise, hp, 700.0, 2)
    hi = bpf(noise, 700.0, lp, 2)
    k = math.log(1000.0)
    ir = lo * np.exp(-t * k / (rt60 * 1.1))[:, None] + hi * np.exp(-t * k / (rt60 * 0.8))[:, None] * 0.85
    ir *= (1.0 - np.exp(-t / 0.008))[:, None]
    ir *= fade_env(n, 0.0, 0.12)[:, None]
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    return ir


def process_delay(send, delay_s=0.46875, fb=0.46, repeats=6, lp_fc=3600.0):
    """Tempo-synced ping-pong delay (3/16 note at 96 BPM = 0.46875 s)."""
    out = np.zeros((N, 2), dtype=np.float64)
    d = int(round(delay_s * SR))
    cur = send.astype(np.float64).copy()
    for k in range(1, repeats + 1):
        # each repeat is slightly darker
        cur = lpf(cur, lp_fc, 1)
        if k % 2 == 1:
            seg = cur[:N - k * d, ::-1]
        else:
            seg = cur[:N - k * d]
        if k * d >= N:
            break
        out[k * d:] += seg * (fb ** k)
    out = hpf(out, 220.0, 2)
    return out


def kweight(x):
    """BS.1770 K-weighting filter (48 kHz coefficients)."""
    b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
    a1 = np.array([1.0, -1.69065929318241, 0.73248077421585])
    b2 = np.array([1.0, -2.0, 1.0])
    a2 = np.array([1.0, -1.99004745483398, 0.99007225036621])
    y = signal.lfilter(b1, a1, x, axis=0)
    y = signal.lfilter(b2, a2, y, axis=0)
    return y


def integrated_lufs(x):
    """BS.1770-4 integrated loudness, 400 ms blocks / 100 ms hop, absolute + relative gating."""
    y = kweight(np.asarray(x, dtype=np.float64))
    e = y[:, 0] ** 2 + y[:, 1] ** 2
    cs = np.concatenate(([0.0], np.cumsum(e)))
    blk = int(0.4 * SR)
    hop = int(0.1 * SR)
    starts = np.arange(0, len(e) - blk + 1, hop)
    if len(starts) == 0:
        return -99.0
    block = (cs[starts + blk] - cs[starts]) / blk
    with np.errstate(divide="ignore"):
        l = -0.691 + 10.0 * np.log10(np.maximum(block, 1e-20))
    abs_keep = l > -70.0
    if not np.any(abs_keep):
        return -99.0
    rel = -0.691 + 10.0 * np.log10(np.mean(block[abs_keep])) - 10.0
    keep = (l > -70.0) & (l > rel) & (l > -80.0)
    if not np.any(keep):
        return -99.0
    return float(-0.691 + 10.0 * np.log10(np.mean(block[keep])))


def k_level_ungated(x):
    """K-weighted, ungated level of an excerpt (useful for section-to-section comparison)."""
    y = kweight(np.asarray(x, dtype=np.float64))
    e = float(np.mean(y[:, 0] ** 2 + y[:, 1] ** 2))
    return -0.691 + 10.0 * math.log10(max(e, 1e-20))


def true_peak_4x(x):
    """Inter-sample true peak estimate via 4x polyphase oversampling."""
    y = signal.resample_poly(x, 4, 1, axis=0)
    return float(db(np.max(np.abs(y))))


def limit_lookahead(x, ceiling=0.86, look_ms=5.0):
    """Transparent zero-phase-ish look-ahead peak limiter (max 3x look window).
    Returns (limited, gain, min_gain_db).  Hard guarantee: sample peak <= ceiling."""
    W = max(16, int(look_ms * SR / 1000.0))
    a = np.max(np.abs(x), axis=1)
    # env[n] = max of a over [n, n+3W-1]  (max over look-ahead horizon)
    env = maximum_filter1d(a[::-1], size=3 * W)[::-1]
    gain = np.minimum(1.0, ceiling / np.maximum(env, 1e-12))
    ker = np.ones(W) / W
    gain = np.convolve(gain, ker, mode="same")
    y = x * gain[:, None]
    pk = np.max(np.abs(y))
    if pk > ceiling:                       # safety margin (roundoff)
        f = ceiling / pk
        y *= f
        gain *= f
    return y, gain, float(db(np.min(gain)))



def write_wav24(path, x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    x = np.clip(x, -1.0, 1.0)
    ints = np.round(x * 8388607.0).astype(np.int32)
    ints = np.clip(ints, -8388608, 8388607)
    b = np.empty((len(x), 2, 3), dtype=np.uint8)
    b[:, :, 0] = (ints & 0xFF).astype(np.uint8)
    b[:, :, 1] = ((ints >> 8) & 0xFF).astype(np.uint8)
    b[:, :, 2] = ((ints >> 16) & 0xFF).astype(np.uint8)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(b.tobytes())


def run_ffprobe(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                            "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            return json.loads(r.stdout)
    except Exception as e:
        print("ffprobe error", e)
    return {}


def run_ffmpeg_ebur128(path):
    """Measure with ffmpeg's ebur128 filter and parse summary; returns dict or None."""
    ff = "/opt/homebrew/bin/ffmpeg" if os.path.exists("/opt/homebrew/bin/ffmpeg") else "ffmpeg"
    try:
        r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", str(path), "-filter_complex",
                            "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=240)
        txt = r.stderr
        import re
        out = {}
        m = re.search(r"Integrated loudness:\s*\n\s*I:\s*([\-0-9.]+)\s*LUFS", txt)
        if m:
            out["integrated_lufs"] = float(m.group(1))
        m = re.search(r"Loudness range:\s*\n\s*LRA:\s*([\-0-9.]+)\s*LU", txt)
        if m:
            out["lra_lu"] = float(m.group(1))
        m = re.search(r"True peak:\s*\n\s*Peak:\s*([\-0-9.]+)\s*dBFS", txt)
        if m:
            out["true_peak_dbfs"] = float(m.group(1))
        return out
    except Exception as e:
        print("ebur128 error:", e)
        return None


def analyze_sections(x):
    rows = []
    for (name, b0, b1, f0, f1, desc) in SECTIONS:
        i0, i1 = b0 * SPB, b1 * SPB
        seg = x[i0:i1]
        rows.append(dict(name=name, beat0=b0, beat1=b1, frame0=f0, frame1=f1,
                         t0=round(b0 * BEAT, 4), t1=round(b1 * BEAT, 4),
                         desc=desc,
                         rms_db=round(float(db(rms(seg))), 2),
                         peak_db=round(float(db(peak(seg))), 2),
                         k_loudness_ungated=round(k_level_ungated(seg), 2)))
    return rows


def print_section_table(rows):
    print("\nMastered section levels:")
    print("sec    t0      t1      RMS dBFS  peak dBFS  K-level  desc")
    for r in rows:
        print(f"{r['name']:6s} {r['t0']:6.2f}  {r['t1']:6.2f}   {r['rms_db']:7.2f}   {r['peak_db']:7.2f}   {r['k_loudness_ungated']:6.2f}  {r['desc']}")




# =============================================================================
# SD extra instruments
# =============================================================================

def piano_note(freq, dur=2.0, bright=0.55, seed=0):
    """Felt-piano-like additive note."""
    n = int(max(0.32, dur) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + int(freq * 7) % 10007)
    sig = np.zeros(n)
    K = int(min(10, max(3, 9500.0 / max(freq, 30.0))))
    for k in range(1, K + 1):
        amp = (bright ** (k - 1)) / (k ** 1.35)
        tau = (0.52 + dur * 0.42) / (1.0 + 0.40 * (k - 1))
        fk = freq * k
        sig += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    na = int(0.020 * SR)
    sig[:na] += bpf(rng.standard_normal(na), 280.0, 2200.0, 2) * np.exp(-np.arange(na) / (0.0035 * SR)) * 0.022
    sig *= (1.0 - np.exp(-t / 0.0045))
    sig *= fade_env(n, 0.0, min(0.07, dur * 0.25))
    sig = lpf(sig, 7800.0, 2)
    sig = hpf(sig, 45.0, 2)
    return norm_peak(sig, 0.95)


def brass_note(freq, dur_s, bright=0.42, seed=0, attack=0.07, release=0.24):
    """Warm horn / soft brass ensemble note (monophonic)."""
    n = int((max(0.12, dur_s) + release + 0.04) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + int(freq * 5) % 9973)
    vib = 1.0 + 0.0014 * np.clip((t - 0.18) / 0.25, 0.0, 1.0) * np.sin(2 * np.pi * 4.8 * t + rng.uniform(0, 6.28))
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    sig = np.zeros(n)
    K = int(min(14, 5200.0 / max(freq, 30.0)))
    for k in range(1, K + 1):
        amp = (bright ** (k - 1)) / (k ** 1.15)
        sig += amp * np.sin(k * ph + rng.uniform(0, 6.28))
    sig *= fade_env(n, attack, release)
    sig *= 0.88 + 0.12 * np.exp(-t / 0.4)
    sig = np.tanh(1.35 * sig) / 1.35
    sig = lpf(hpf(sig, 55.0, 2), 5200.0, 2)
    return norm_peak(sig, 0.95)


def bronze_bell(freq, dur=4.5, decay=1.7, seed=0, bright=0.55):
    """Large bronze temple / tower bell: inharmonic partials with slow beating decay."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + int(freq * 3) % 9973)
    ratios = [0.5, 1.0, 1.2, 1.5, 2.0, 2.4, 3.0, 4.0, 5.33, 6.67, 8.0]
    amps = [0.26, 1.0, 0.36, 0.28, 0.50, 0.22, 0.25, 0.14, 0.09, 0.055, 0.035]
    sig = np.zeros(n)
    for r, a in zip(ratios, amps):
        f = freq * r
        if f > 18000:
            continue
        if r >= 2.0:
            a *= (0.55 + 0.55 * bright)
        if r < 1.0:
            tau = decay * 1.25
        elif r <= 1.5:
            tau = decay
        elif r <= 3.0:
            tau = decay * 0.45
        else:
            tau = decay * 0.18
        ph = rng.uniform(0, 6.28)
        beat = 1.0 + 0.0018 * rng.uniform(-1, 1)
        w = 2 * np.pi * f * t
        sig += a * (0.72 * np.sin(w + ph) + 0.28 * np.sin(w * beat + ph + 0.7)) * np.exp(-t / tau)
    na = int(0.025 * SR)
    sig[:na] += bpf(rng.standard_normal(na), 700.0, 4200.0, 2) * np.exp(-np.arange(na) / (0.004 * SR)) * 0.05
    sig *= (1 - np.exp(-t / 0.003))
    sig *= fade_env(n, 0.0, min(0.25, dur * 0.25))
    sig = lpf(hpf(sig, 35.0, 2), 9500.0, 2)
    return norm_peak(sig, 0.95)


# =============================================================================
# QINGDAO — 向海而书 · A CAMPUS BY THE SEA — data
# =============================================================================

SECTIONS = [
    ("INTRO", 0, 8, 0, 120, "sea air / piano motif / swell"),
    ("S01", 8, 14, 120, 210, "panorama"),
    ("S02", 14, 20, 210, 300, "West Gate"),
    ("S03", 20, 28, 300, 420, "Library on terracotta"),
    ("S04", 28, 34, 420, 510, "Ding Museum"),
    ("S05", 34, 40, 510, 600, "Sports Centre / sails"),
    ("S06", 40, 46, 600, 690, "Huiwen Square dialogue"),
    ("S07", 46, 52, 690, 780, "Courtyards"),
    ("S08", 52, 58, 780, 870, "Fenghuangju"),
    ("S09", 58, 66, 870, 990, "finale: toward the sea"),
    ("END", 66, 72, 990, 1080, "end card"),
]

QD_CHORDS = {
    "Dadd9":  dict(bass=38, pad=[50, 57, 66, 69, 76], arp=[62, 66, 69, 74, 76, 78, 81, 86]),
    "Dmaj9":  dict(bass=38, pad=[50, 57, 66, 73, 76], arp=[62, 66, 69, 73, 74, 76, 78, 81]),
    "Bm9":    dict(bass=35, pad=[47, 54, 62, 69, 73], arp=[59, 62, 66, 69, 71, 73, 74, 78]),
    "Gadd9":  dict(bass=31, pad=[43, 50, 59, 62, 69], arp=[55, 59, 62, 67, 69, 71, 74, 79]),
    "Aadd9":  dict(bass=33, pad=[45, 52, 61, 64, 71], arp=[57, 61, 64, 69, 71, 73, 76, 81]),
    "Em9":    dict(bass=40, pad=[47, 55, 59, 64, 66], arp=[55, 59, 64, 66, 67, 71, 74, 78]),
}

QD_TL = [
    (8, 11, "Dadd9"), (11, 14, "Bm9"),
    (14, 17, "Gadd9"), (17, 20, "Aadd9"),
    (20, 24, "Bm9"), (24, 28, "Gadd9"),
    (28, 31, "Em9"), (31, 34, "Aadd9"),
    (34, 37, "Bm9"), (37, 40, "Gadd9"),
    (40, 43, "Dadd9"), (43, 46, "Gadd9"),
    (46, 49, "Em9"), (49, 52, "Aadd9"),
    (52, 55, "Bm9"), (55, 58, "Gadd9"),
    (58, 60, "Gadd9"), (60, 62, "Aadd9"), (62, 64, "Bm9"), (64, 66, "Aadd9"),
    (66, 72, "Dmaj9"),
]


def chord_at(b):
    for b0, b1, ch in QD_TL:
        if b0 <= b < b1:
            return QD_CHORDS[ch]
    return QD_CHORDS["Dmaj9"]


# signature motif 5-6-1-2-1  (A B D E D), extended "toward the sea" theme
QD_INTRO = [(0.75, 1.0, 69), (1.75, 0.5, 71), (2.25, 0.5, 74), (3.0, 1.2, 76),
            (4.25, 1.0, 74), (5.25, 1.0, 78), (6.25, 0.5, 76), (6.75, 0.75, 74)]
QD_S1 = [(0, 1, 69), (1, 0.5, 71), (1.5, 0.5, 74), (2, 1, 76), (3, 1, 74),
         (4, 1, 78), (5, 0.5, 76), (5.5, 0.5, 74)]
QD_S2 = [(0, 1.25, 62), (1.25, 0.25, 64), (1.5, 1.0, 66), (2.5, 1.0, 69), (3.5, 0.5, 66),
         (4.0, 0.5, 64), (4.5, 0.5, 66), (5.0, 0.5, 69), (5.5, 0.5, 66)]
QD_S4 = [(0, 1.5, 71), (1.5, 0.5, 69), (2, 1, 67), (3, 1, 66), (4, 1, 64), (5, 1, 66)]
QD_S5 = [(0, 0.5, 78), (0.5, 0.5, 76), (1, 0.5, 74), (1.5, 0.5, 76), (2, 1, 78),
         (3, 0.5, 81), (3.5, 0.5, 78), (4, 1, 76), (5, 1, 74)]
QD_S6A = [(0, 1, 66), (1, 0.5, 69), (1.5, 0.5, 71), (2, 1, 74)]
QD_S6B = [(3.0, 0.5, 76), (3.5, 0.5, 78), (4, 1, 76), (5, 0.5, 74), (5.5, 0.5, 71)]
QD_S7 = [(0, 0.75, 74), (0.75, 0.25, 76), (1, 1, 78), (2, 0.5, 76), (2.5, 0.5, 74),
         (3, 1, 71), (4, 0.5, 74), (4.5, 0.5, 76), (5, 1, 74)]
QD_S8 = [(0, 0.5, 71), (0.5, 0.5, 74), (1, 0.5, 76), (1.5, 0.5, 78), (2, 1, 81),
         (3, 0.5, 78), (3.5, 0.5, 76), (4, 1, 74), (5, 0.5, 76), (5.5, 0.5, 78)]
QD_THEME = [(0, 1, 69), (1, 0.5, 71), (1.5, 0.5, 74), (2, 1, 76), (3, 1, 74),
            (4, 1, 78), (5, 0.5, 76), (5.5, 0.5, 74), (6, 1, 71), (7, 1, 69)]
QD_END = [(0, 0.75, 78), (0.75, 0.25, 76), (1, 1, 74), (2, 1, 71), (3, 1.5, 69), (4.5, 1.5, 74)]

PATS = {
    "A8": [0, 2, 4, 3, 5, 4, 2, 1],
    "B8": [0, 2, 4, 5, 4, 3, 2, 1],
    "C8": [0, 3, 2, 4, 5, 4, 3, 1],
    "A16": [0, 1, 2, 3, 4, 3, 2, 1, 0, 2, 4, 5, 4, 3, 2, 1],
    "B16": [0, 2, 1, 3, 2, 4, 3, 5, 4, 3, 2, 1, 2, 4, 5, 3],
    "C16": [0, 2, 4, 5, 4, 2, 3, 1, 0, 2, 4, 6, 5, 4, 2, 1],
    "D16": [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1, 0, 1],
}

QD_ARP_PLAN = [
    (8, 14, 0.5, "A8", 0.50, "piano"),
    (14, 20, 0.5, "B8", 0.55, "piano"),
    (20, 28, 0.25, "C16", 0.62, "harp"),
    (28, 34, 0.5, "C8", 0.52, "piano"),
    (34, 40, 0.25, "A16", 0.66, "harp"),
    (40, 46, 0.5, "B8", 0.46, "piano"),
    (46, 52, 0.25, "B16", 0.55, "piano"),
    (46, 52, 0.5, "A8", 0.42, "harp"),
    (52, 58, 0.25, "C16", 0.60, "harp"),
    (52, 58, 0.5, "A8", 0.42, "piano"),
    (58, 66, 0.25, "D16", 0.66, "piano"),
    (58, 66, 0.25, "C16", 0.62, "harp"),
]

# ---------------------------------------------------------------------------
# QD mix buses / plans
# ---------------------------------------------------------------------------

GROUP_NAMES = ["bass", "pads", "piano", "arp", "lead", "drums", "textures", "fx"]
GROUP = {k: np.zeros((N, 2), dtype=np.float64) for k in GROUP_NAMES}
SEND_HALL = np.zeros((N, 2), dtype=np.float64)
SEND_PLATE = np.zeros((N, 2), dtype=np.float64)
SEND_DELAY = np.zeros((N, 2), dtype=np.float64)


def mixin(buf, group, dry=1.0, hall=0.0, plate=0.0, delay=0.0):
    if dry:
        GROUP[group] += buf * dry
    if hall:
        SEND_HALL[:] += buf * hall
    if plate:
        SEND_PLATE[:] += buf * plate
    if delay:
        SEND_DELAY[:] += buf * delay


# calibrated mix gains
G_INTRO_PAD = 0.235
G_PAD = 0.250
G_HALO = 0.090
G_CHOIR = 0.300
G_SUB = 0.265
G_PULSE = 0.230
G_PIANO = 0.270
G_PIANO_ARP = 0.190
G_HARP = 0.230
G_FLUTE = 0.255
G_HORN = 0.250
G_BRASS = 0.200
G_CELESTA = 0.155
G_BELL = 0.300
G_KICK = 0.600
G_HB = 0.300
G_CLAP = 0.360
G_SNARE = 0.430
G_HAT = 0.110
G_OPEN = 0.120
G_SHAKER = 0.085
G_RIM = 0.280
G_ROLL = 0.210
G_BOOM = 0.480
G_CRASH = 0.220
G_BRAAM = 0.220
G_RISER = 0.380
G_WHOOSH = 0.280
G_AIR = 0.100
G_SPARKLE = 0.150
G_WATER = 0.160


def qd_kicks():
    ks = []
    for b in range(8, 66):
        if b < 14:
            v = 0.72
        elif b < 20:
            v = 0.78
        elif b < 28:
            v = 0.84
        elif b < 34:
            v = 0.80
        elif b < 40:
            v = 0.82
        elif b < 46:
            v = 0.76
        elif b < 52:
            v = 0.83
        elif b < 58:
            v = 0.88
        else:
            v = 0.94
        if 40 <= b < 46 and b % 2 == 1:
            continue
        ks.append((float(b), v, 1 if b >= 58 else 0))
    for b in (13.5, 19.5, 27.5, 33.5, 39.5, 45.5, 51.5, 57.5, 65.5):
        ks.append((b, 0.46, 1 if b >= 58 else 0))
    return ks


QD_KICKS = qd_kicks()


def build_duck(kicks):
    duck = np.zeros(N, dtype=np.float64)
    w = int(0.0015 * SR)
    for b, v, h in kicks:
        i = int(round(b * SPB))
        n = min(int(0.50 * SR), N - i)
        if n <= 0:
            continue
        tt = np.arange(n) / SR
        c = np.exp(-tt / 0.135) * v
        c[:w] *= np.linspace(0.0, 1.0, w)
        np.maximum(duck[i:i + n], c, out=duck[i:i + n])
    return duck


DUCK = build_duck(QD_KICKS)


# =============================================================================
# QINGDAO builders
# =============================================================================

def build_pads():
    pad = np.zeros((N, 2))
    intro = intro_drone([38, 45, 50, 52, 57], 5.25, SEED + 101, attack=2.45, release=0.48)
    place(pad, 0.0, intro, gain=G_INTRO_PAD)
    n_ch = len(QD_TL)
    for i, (b0, b1, ch) in enumerate(QD_TL):
        dur_sec = (b1 - b0) * BEAT
        if i == 0:
            start = b0 - 0.10
            dur = dur_sec + 0.10 + 0.38
            atk, rel = 0.20, 0.36
        elif i == n_ch - 1:
            start = b0 - 0.03
            dur = (72.0 - start) * BEAT
            atk, rel = 0.07, 1.30
        else:
            start = b0 - 0.025
            dur = dur_sec + 0.025 + 0.36
            atk, rel = 0.15, 0.34
        sig = pad_chord(QD_CHORDS[ch]["pad"], dur, SEED + 1100 + i, attack=atk, release=rel)
        place(pad, start, sig, gain=G_PAD)
    br = automation([(0, 0.08), (6, 0.12), (8, 0.36), (14, 0.40), (20, 0.52), (28, 0.50),
                     (34, 0.55), (40, 0.50), (46, 0.58), (52, 0.66), (58, 0.82),
                     (62, 0.90), (66, 0.80), (72, 0.55)], smooth_s=0.20)
    pad_f = lpf(pad, 1050.0, 2) * (1.0 - br[:, None]) + lpf(pad, 4300.0, 2) * br[:, None]
    pad_f = hpf(pad_f, 95.0, 2)
    pad_f = chorus_stereo(pad_f, rate=0.21, depth_ms=2.4, delay_ms=14.0, mix=0.35)
    pad_f *= (1.0 - 0.25 * DUCK)[:, None]
    mixin(pad_f, "pads", hall=0.33)

    halo = np.zeros((N, 2))
    for i, (b0, b1, ch) in enumerate(QD_TL):
        notes = [n + 12 for n in QD_CHORDS[ch]["pad"][-3:]]
        dur_sec = (b1 - b0) * BEAT
        if i == n_ch - 1:
            start = b0 - 0.03
            dur = (72.0 - start) * BEAT
            atk, rel = 0.30, 1.15
        else:
            start = b0 - 0.04
            dur = dur_sec + 0.04 + 0.70
            atk, rel = 0.45, 0.70
        sig = halo_chord(notes, dur, SEED + 2100 + i, attack=atk, release=rel)
        place(halo, start, sig, gain=G_HALO)
    halo = lpf(hpf(halo, 300.0, 2), 5200.0, 2)
    halo *= automation([(0, 0.0), (7.8, 0.0), (8, 0.65), (20, 0.62), (28, 0.55), (34, 0.68),
                        (40, 0.60), (46, 0.72), (52, 0.78), (58, 0.92), (66, 0.88),
                        (70.5, 0.55), (72, 0.0)], smooth_s=0.12)[:, None]
    halo *= (1.0 - 0.15 * DUCK)[:, None]
    mixin(halo, "pads", hall=0.55)

    # wordless choir only for the finale + end card
    choir = np.zeros((N, 2))
    for i, (b0, b1, ch) in enumerate(QD_TL):
        if b0 < 58:
            continue
        dur_sec = (b1 - b0) * BEAT
        if b0 >= 66:
            start = b0 - 0.03
            dur = (72.0 - start) * BEAT
            atk, rel = 0.35, 1.20
        else:
            start = b0 - 0.04
            dur = dur_sec + 0.04 + 0.65
            atk, rel = 0.35, 0.65
        sig = vowel_chord(QD_CHORDS[ch]["pad"][-3:], dur, SEED + 3100 + i, attack=atk, release=rel)
        place(choir, start, sig, gain=G_CHOIR)
    choir = lpf(hpf(choir, 170.0, 2), 3800.0, 2)
    choir *= automation([(0, 0.0), (57.0, 0.0), (58.0, 0.62), (62, 0.88), (66, 1.0),
                         (70.5, 0.72), (72, 0.0)], smooth_s=0.15)[:, None]
    choir *= (1.0 - 0.15 * DUCK)[:, None]
    mixin(choir, "pads", hall=0.62)


def build_bass():
    sub = np.zeros((N, 2))
    intro_s = sub_note(float(mtof(38)), 5.30, attack=2.50, release=0.42)
    place(sub, 0.0, intro_s, gain=0.90 * G_SUB)
    for i, (b0, b1, ch) in enumerate(QD_TL):
        f = float(mtof(QD_CHORDS[ch]["bass"]))
        if i == len(QD_TL) - 1:
            st = b0 - 0.02
            d = (72.0 - st) * BEAT
            sig = sub_note(f, d, attack=0.025, release=1.20)
        else:
            st = b0 - 0.03
            d = (b1 - b0) * BEAT + 0.10
            sig = sub_note(f, d, attack=0.022, release=0.11)
        place(sub, st, sig, gain=G_SUB)
    sub = hpf(sub, 28.0, 2)
    sub *= (1.0 - 0.37 * DUCK)[:, None]
    mixin(sub, "bass")

    pulse = np.zeros((N, 2))
    octs = {19.5, 27.5, 33.5, 39.5, 45.5, 51.5, 57.5, 63.5}
    for (b0, b1, ch) in QD_TL:
        root = QD_CHORDS[ch]["bass"]
        if b0 < 14:
            continue
        if b0 >= 66:
            break
        if b0 == 64:                        # 16th-note drive into the finale
            for k in range(8):
                b = 64.0 + 0.25 * k
                v = 0.58 + 0.35 * k / 7.0
                sig = bass_pulse_note(float(mtof(root + (12 if k >= 4 else 0))), 0.16 * BEAT, vel=1.0)
                place(pulse, b, sig, gain=G_PULSE * v)
            continue
        if 40 <= b0 < 46:
            b = b0
            while b < b1 - 1e-6:
                if abs(b - round(b)) < 1e-9 and int(round(b)) % 2 == 0:
                    sig = bass_pulse_note(float(mtof(root)), 0.44 * BEAT, vel=1.0)
                    place(pulse, b, sig, gain=G_PULSE * 0.85)
                b += 0.5
            continue
        b = b0
        k = 0
        while b < b1 - 1e-6:
            v = (1.0, 0.52, 0.80, 0.52)[k % 4]
            m = root + (12 if round(b, 2) in octs else 0)
            if m != root:
                v *= 0.82
            sig = bass_pulse_note(float(mtof(m)), 0.34 * BEAT, vel=1.0)
            place(pulse, b, sig, gain=G_PULSE * v)
            b += 0.5
            k += 1
    pulse = hpf(lpf(pulse, 900.0, 2), 42.0, 2)
    pulse *= (1.0 - 0.50 * DUCK)[:, None]
    mixin(pulse, "bass")


def _arp_pool_at(b):
    for b0, b1, ch in QD_TL:
        if b0 <= b < b1:
            return QD_CHORDS[ch]["arp"]
    return QD_CHORDS["Dmaj9"]["arp"]


def build_keys():
    keys = np.zeros((N, 2))
    arp = np.zeros((N, 2))

    def p_phrase(bus, start, seq, level, octave=0, bright=0.55, ring=1.0, pan=0.0, gain=None):
        gain = G_PIANO if gain is None else gain
        for i, (off, dur, midi) in enumerate(seq):
            f = float(mtof(midi + octave))
            sig = piano_note(f, dur=max(0.55, dur * BEAT + ring), bright=bright,
                             seed=SEED + 5000 + int(start * 11) + i * 17 + octave * 3)
            place(bus, start + off, sig, gain=gain * level * (0.92 + 0.08 * math.sin(i * 1.3)),
                  pan=pan + 0.05 * math.sin(i * 0.9))

    # piano melody statements
    p_phrase(keys, 0.0, QD_INTRO, 0.62, bright=0.50, ring=0.9, pan=-0.04)
    p_phrase(keys, 8.0, QD_S1, 0.55, bright=0.54, pan=-0.04)
    p_phrase(keys, 20.0, QD_THEME, 0.98, bright=0.64, ring=0.9, pan=-0.04)
    p_phrase(keys, 40.0, QD_S6B, 0.72, bright=0.55, pan=0.10)
    p_phrase(keys, 46.0, QD_S7, 0.80, bright=0.56, pan=-0.04)
    p_phrase(keys, 52.0, QD_S8, 0.50, bright=0.55, pan=0.05)
    p_phrase(keys, 58.0, QD_THEME, 0.70, bright=0.62, pan=0.06)
    p_phrase(keys, 58.0, QD_THEME, 0.30, octave=12, bright=0.60, pan=-0.10)
    p_phrase(keys, 66.0, QD_END, 0.80, bright=0.58, ring=1.0, pan=-0.03)
    p_phrase(keys, 66.0, QD_END, 0.28, octave=-12, bright=0.50, pan=0.08)

    # arpeggios (piano / harp)
    for ai, (b0, b1, step, pname, level, style) in enumerate(QD_ARP_PLAN):
        pool = _arp_pool_at(b0)
        pat = PATS[pname]
        steps = int(round((b1 - b0) / step))
        for i in range(steps):
            b = b0 + i * step
            if b >= b1 - 1e-9:
                break
            midi = pool[pat[i % len(pat)]]
            if step == 0.25:
                v = (1.0, 0.58, 0.80, 0.58)[i % 4]
            else:
                v = (1.0, 0.72)[i % 2]
            f = float(mtof(midi))
            if style == "piano":
                sig = piano_note(f, dur=(0.72 if step == 0.25 else 1.05), bright=0.49,
                                 seed=SEED + 5200 + ai * 101 + i)
                place(arp, b, sig, gain=G_PIANO_ARP * level * v,
                      pan=0.13 * math.sin(i * 1.7 + ai))
            else:
                d = 0.62 if step == 0.25 else 0.95
                dec = 0.27 if step == 0.25 else 0.42
                sig = pluck(f, vel=1.0, dur=d, bright=0.80, decay=dec,
                            seed=SEED + 5300 + ai * 101 + i)
                place(arp, b, sig, gain=G_HARP * level * v,
                      pan=0.30 * math.sin(0.8 + i * 1.7 + ai * 0.3))
    # final Dmaj9 harp roll
    pool = QD_CHORDS["Dmaj9"]["arp"]
    for j, ix in enumerate([0, 1, 2, 3, 4, 5, 6, 7]):
        f = float(mtof(pool[ix]))
        sig = pluck(f, vel=1.0, dur=1.7, bright=0.78, decay=0.65, seed=SEED + 5600 + j)
        place(arp, 66.0 + 0.25 * j, sig, gain=G_HARP * 0.48 * (1.0 - 0.04 * j),
              pan=0.25 * (-1) ** j)

    keys = hpf(lpf(keys, 9000.0, 2), 45.0, 2)
    arp = hpf(lpf(arp, 7000.0, 2), 110.0, 2)
    mixin(keys, "piano", hall=0.48, delay=0.22, plate=0.04)
    mixin(arp, "arp", hall=0.34, delay=0.38, plate=0.05)


def build_lead():
    lead = np.zeros((N, 2))

    def flute(start, seq, level, octave=0, pan=-0.12, bus=None):
        bus = lead if bus is None else bus
        for i, (off, dur, midi) in enumerate(seq):
            sig = xiao_note(float(mtof(midi + octave)), max(0.15, dur * BEAT), vel=1.0,
                            seed=SEED + 6000 + int(start * 13) + i * 7)
            place(bus, start + off, sig, gain=G_FLUTE * level, pan=pan + 0.05 * math.sin(i * 1.4))

    def horn(start, seq, level, octave=0, bright=0.40, pan=0.12, bus=None, attack=0.075):
        bus = lead if bus is None else bus
        for i, (off, dur, midi) in enumerate(seq):
            f = float(mtof(midi + octave))
            sig = brass_note(f, max(0.16, dur * BEAT * 0.96), bright=bright,
                             seed=SEED + 6200 + int(start * 13) + i * 7 + octave,
                             attack=attack, release=0.24)
            place(bus, start + off, sig, gain=G_HORN * level, pan=pan)

    def celesta(start, seq, level, octave=12, bright=0.50, decay=0.82, pan=0.0, bus=None, only=None):
        bus = lead if bus is None else bus
        for i, (off, dur, midi) in enumerate(seq):
            if only is not None and i not in only:
                continue
            f = float(mtof(midi + octave))
            sig = fm_bell(f, dur=max(0.9, dur * BEAT + 0.72), bright=bright, decay=decay,
                          seed=SEED + 6400 + int(start * 13) + i * 7 + octave)
            place(bus, start + off, sig, gain=G_CELESTA * level, pan=pan + 0.12 * math.sin(i * 1.9))

    def brass_chord(start, chname, dur_beats, level, bright=0.48, octave=0, notes_idx=(1, 2, 3), bus=None):
        bus = lead if bus is None else bus
        notes = QD_CHORDS[chname]["pad"]
        for j, ix in enumerate(notes_idx):
            f = float(mtof(notes[ix] + octave))
            sig = brass_note(f, max(0.2, dur_beats * BEAT * 0.95), bright=bright,
                             seed=SEED + 6500 + int(start * 13) + j, attack=0.09, release=0.28)
            place(bus, start, sig, gain=G_BRASS * level, pan=-0.18 + 0.18 * j)

    # flute lines
    flute(8.0, QD_S1, 0.64)
    flute(34.0, QD_S5, 0.76, pan=-0.10)
    flute(40.0, QD_S6A, 0.62)
    flute(52.0, QD_S8, 0.68)
    # horn lines
    horn(14.0, QD_S2, 0.84, bright=0.38)
    horn(28.0, QD_S4, 0.86, bright=0.40)
    horn(58.0, QD_THEME, 0.92, bright=0.44, pan=0.10)
    horn(58.0, QD_THEME, 0.36, octave=-12, bright=0.38, pan=-0.15)
    # celesta sparkles / echoes
    celesta(20.0, QD_THEME, 0.34, octave=12, bright=0.50, only={0, 2, 4, 6, 8, 9})
    celesta(34.0, QD_S5, 0.20, octave=12, bright=0.50, decay=0.72, only={0, 2, 4, 5, 8})
    celesta(58.0, QD_THEME, 0.22, octave=12, bright=0.52, only={0, 2, 4, 6, 8})
    celesta(66.0, QD_END, 0.26, octave=12, bright=0.48, decay=0.95, only={0, 2, 4, 5})
    # soft brass chord beds: sail section + finale
    for (st, dur, ch) in [(34.0, 2.9, "Bm9"), (37.0, 2.9, "Gadd9")]:
        brass_chord(st, ch, dur, 0.34, bright=0.44, notes_idx=(1, 2, 3))
    for (st, dur, ch) in [(58.0, 1.9, "Gadd9"), (60.0, 1.9, "Aadd9"), (62.0, 1.9, "Bm9"), (64.0, 1.9, "Aadd9")]:
        brass_chord(st, ch, dur, 0.56, bright=0.48, notes_idx=(1, 2, 3))
    brass_chord(66.0, "Dmaj9", 4.6, 0.42, bright=0.43, notes_idx=(1, 2, 3))

    lead = hpf(lpf(lead, 8000.0, 2), 90.0, 2)
    mixin(lead, "lead", hall=0.48, delay=0.20, plate=0.04)


def build_drums():
    drums = np.zeros((N, 2))
    kick_soft = make_kick(0.0, 11)
    kick_heavy = make_kick(1.0, 13)
    for b, v, h in QD_KICKS:
        place(drums, b, kick_heavy if h else kick_soft, gain=G_KICK * v)

    hb = make_heartbeat(12)
    for b in (2.0, 3.0, 4.0, 5.0, 6.0, 7.0):
        g = G_HB * (0.28 + 0.07 * (b - 2.0))
        place(drums, b, hb, gain=g)
        place(drums, b + 0.27, hb, gain=g * 0.62)

    clap = make_clap(21)
    snare = make_snare(22)
    for b in range(21, 66, 2):
        if 40 <= b < 46:
            continue
        if b < 28:
            v = 0.40
        elif b < 40:
            v = 0.48
        elif b < 58:
            v = 0.52
        else:
            v = 0.72
        if b < 58:
            place(drums, b, clap, gain=G_CLAP * v)
        else:
            place(drums, b, snare, gain=G_SNARE * v)
    rim = make_rim(42)
    for b in (15, 17, 19):
        place(drums, b, rim, gain=G_RIM * 0.40, pan=-0.2 if b % 4 == 3 else 0.2)
    for b in (41, 43, 45):
        place(drums, b, rim, gain=G_RIM * 0.55, pan=-0.18 if b % 4 == 1 else 0.18)

    hats = [make_hat(31 + i, False) for i in range(4)]
    opens = [make_hat(51 + i, True) for i in range(2)]
    shakers = [make_shaker(41 + i) for i in range(3)]

    def hat_run(b0, b1, step, lvl, ramp=None):
        k = 0
        b = b0
        while b < b1 - 1e-6:
            if step == 0.25:
                av = (1.0, 0.42, 0.72, 0.42)[k % 4]
            elif step == 0.5:
                av = (1.0, 0.62)[k % 2]
            else:
                av = (1.0, 0.38, 0.62, 0.38, 0.8, 0.38, 0.62, 0.38)[k % 8]
            gg = lvl * av
            if ramp is not None:
                gg *= ramp(b)
            place(drums, b, hats[k % len(hats)], gain=G_HAT * gg, pan=0.10 * ((k % 3) - 1))
            b += step
            k += 1

    hat_run(14, 20, 0.5, 0.68)
    hat_run(20, 58, 0.25, 0.80)
    hat_run(58, 66, 0.25, 0.88)
    hat_run(64, 66, 0.125, 0.46)
    # shaker 16ths / 8ths through the middle and climax
    for k, b in enumerate(np.arange(14.0, 66.0, 0.25)):
        sec = "early" if b < 20 else ("mid" if b < 40 else ("late" if b < 58 else "fin"))
        base = {"early": 0.34, "mid": 0.48, "late": 0.42, "fin": 0.52}[sec]
        if 40 <= b < 46:
            base = 0.32
        if k % 2:
            base *= 0.68
        place(drums, b, shakers[k % 3], gain=G_SHAKER * base, pan=0.18 * ((k % 3) - 1))

    open_beats = [15.5, 17.5, 19.5, 23.5, 27.5, 31.5, 35.5, 39.5, 43.5, 47.5, 51.5, 55.5, 57.5,
                  59.5, 61.5, 63.5, 65.5]
    for i, b in enumerate(open_beats):
        lv = 0.55 + 0.38 * (i / max(1, len(open_beats) - 1))
        place(drums, b, opens[i % 2], gain=G_OPEN * lv, pan=0.16 * (-1) ** i)

    roll = make_snare_roll(23)
    rolls = [(6.5, 8.0, 0.06, 0.52), (18.75, 20.0, 0.04, 0.26), (26.5, 28.0, 0.04, 0.26),
             (33.0, 34.0, 0.04, 0.30), (38.5, 40.0, 0.035, 0.24), (45.0, 46.0, 0.03, 0.22),
             (51.0, 52.0, 0.04, 0.28), (57.0, 58.0, 0.06, 0.52), (64.5, 66.0, 0.07, 0.62)]
    for (b0, b1, v0, v1) in rolls:
        n = int(round((b1 - b0) / 0.25))
        for k in range(n):
            b = b0 + 0.25 * k
            v = v0 + (v1 - v0) * (k / max(1, n - 1)) ** 1.5
            place(drums, b, roll, gain=G_ROLL * v, pan=-0.08 + 0.14 * (k % 2))
    for k in range(8):
        b = 65.0 + 0.125 * k
        place(drums, b, roll, gain=G_ROLL * (0.42 + 0.32 * k / 7.0), pan=0.10 * (-1) ** k)

    drums = hpf(drums, 28.0, 2)
    mixin(drums, "drums", plate=0.12, hall=0.04)


def build_textures():
    rng = np.random.default_rng(SEED + 40001)
    t = np.arange(N, dtype=np.float64) / SR
    # sea-air bed: band-limited noise with slow wave swells
    w = rng.standard_normal((N, 2))
    w = bpf(w, 260.0, 2600.0, 2)
    swell = 0.58 + 0.24 * np.sin(2 * np.pi * 0.17 * t + 0.4) + 0.10 * np.sin(2 * np.pi * 0.335 * t + 1.3)
    w *= swell[:, None]
    w = lpf(hpf(w, 180.0, 2), 3300.0, 2)
    w *= (10.0 ** (-20.0 / 20.0) / rms(w)) * G_AIR
    w *= automation([(0, 0.45), (3, 0.70), (4.5, 0.90), (8, 0.75), (14, 0.60), (20, 0.55),
                     (34, 0.60), (46, 0.62), (52, 0.70), (58, 0.80), (66, 0.75),
                     (70, 0.50), (72, 0.0)], smooth_s=0.20)[:, None]
    mixin(w, "textures", hall=0.18)

    # sparkle grains: D major pentatonic high
    grains = np.zeros((N, 2))
    grng = np.random.default_rng(SEED + 40111)
    sp_pitches = [86, 88, 90, 93, 95, 98]
    zones = [(0.5, 8.0, 0.25, 0.24), (8.0, 20.0, 0.5, 0.16), (20.0, 40.0, 0.5, 0.10),
             (40.0, 58.0, 0.5, 0.11), (58.0, 66.0, 0.25, 0.26), (66.0, 70.0, 0.5, 0.20)]
    for zi, (z0, z1, st, prob) in enumerate(zones):
        b = z0
        k = 0
        while b < z1 - 1e-9:
            if grng.random() < prob:
                m = int(grng.choice(sp_pitches))
                dur = float(grng.uniform(0.35, 0.65))
                sig = sparkle_grain(float(mtof(m)), dur=dur, seed=SEED + 41000 + zi * 100 + k)
                place(grains, b, sig, gain=G_SPARKLE * float(grng.uniform(0.38, 1.0)),
                      pan=float(grng.uniform(-0.6, 0.6)))
            b += st
            k += 1
    mixin(grains, "textures", hall=0.55, delay=0.35)

    # water glints for the sail section + finale
    water = np.zeros((N, 2))
    wrng = np.random.default_rng(SEED + 40222)
    wp = [88, 90, 93, 95, 98]
    for k in range(14):
        b = 34.0 + wrng.uniform(0.2, 5.6)
        m = int(wrng.choice(wp))
        sig = water_drop(float(mtof(m)), seed=SEED + 42000 + k, dur=float(wrng.uniform(0.7, 1.0)))
        place(water, b, sig, gain=G_WATER * float(wrng.uniform(0.35, 0.8)),
              pan=float(wrng.uniform(-0.7, 0.7)))
    for k in range(8):
        b = 59.0 + wrng.uniform(0.0, 6.0)
        m = int(wrng.choice(wp))
        sig = water_drop(float(mtof(m)), seed=SEED + 42100 + k, dur=float(wrng.uniform(0.7, 1.0)))
        place(water, b, sig, gain=G_WATER * float(wrng.uniform(0.3, 0.65)),
              pan=float(wrng.uniform(-0.7, 0.7)))
    for i, (b, m) in enumerate([(67.0, 90), (68.5, 93), (69.75, 86)]):
        sig = water_drop(float(mtof(m)), seed=SEED + 42200 + i, dur=1.0)
        place(water, b, sig, gain=G_WATER * 0.42, pan=0.4 * (-1) ** i)
    mixin(water, "textures", hall=0.70, delay=0.40)


def build_fx():
    fx = np.zeros((N, 2))
    impacts = [(8, 0.90), (14, 0.34), (20, 0.40), (28, 0.30), (34, 0.34),
               (40, 0.24), (46, 0.30), (52, 0.38), (58, 0.85), (66, 0.74)]
    for i, (b, g) in enumerate(impacts):
        bass_m = chord_at(b)["bass"]
        f = float(mtof(bass_m))
        boom = impact_boom(f, dur=1.9 + 0.6 * g, decay=0.42 + 0.25 * g)
        place(fx, b, boom, gain=G_BOOM * g)
        crash = crash_noise(seed=SEED + 51000 + i, dur=2.2 + 1.2 * g,
                            decay=0.42 + 0.42 * g, bright=0.50 + 0.18 * g)
        place(fx, b, crash, gain=G_CRASH * g)
        if g >= 0.6:
            br = braam(f, [bass_m, bass_m + 7, bass_m + 12], dur=2.0 + 0.4 * g,
                       seed=SEED + 52000 + i, cutoff=470.0 + 160.0 * g)
            place(fx, b, br, gain=G_BRAAM * (0.5 + 0.45 * g) * g)

    risers = [(8, 2.4, 280, 5200, 0.42, 2.3, 101), (20, 1.2, 400, 3600, 0.20, 2.0, 102),
              (34, 0.9, 420, 4200, 0.16, 2.0, 103), (40, 0.9, 400, 3600, 0.14, 2.0, 104),
              (58, 1.5, 300, 5200, 0.26, 2.2, 105), (66, 1.05, 420, 4600, 0.30, 2.2, 106)]
    for (endb, d, f0, f1, g, curve, seed) in risers:
        sig = sweep_noise(d, f0, f1, seed=SEED + 53000 + seed, curve=curve, q=1.6, tail_fade=0.035)
        place(fx, endb - d / BEAT, sig, gain=G_RISER * g)
    # soft airy reverse swell across the intro (less percussive than a riser)
    sig = sweep_noise(1.3, 1100, 6500, seed=SEED + 53100, curve=1.8, q=1.5, tail_fade=0.04)
    place(fx, 8.0 - (1.3 + 2.4) / BEAT, sig, gain=G_RISER * 0.20)

    whooshes = [(8, 0.65, 3600, 500, 0.14, 201), (14, 0.50, 2800, 500, 0.10, 202),
                (20, 0.55, 3000, 500, 0.11, 203), (28, 0.50, 2600, 500, 0.09, 204),
                (34, 0.55, 3000, 500, 0.10, 205), (40, 0.65, 2400, 500, 0.09, 206),
                (46, 0.55, 2800, 500, 0.10, 207), (52, 0.55, 3000, 500, 0.11, 208),
                (58, 0.90, 4600, 450, 0.20, 209), (66, 1.0, 3200, 420, 0.16, 210)]
    for (b, d, f0, f1, g, seed) in whooshes:
        sg = sweep_noise(d, f1, f0, seed=SEED + 54000 + seed, curve=0.9, q=1.5, tail_fade=0.03)[::-1].copy()
        place(fx, b, sg, gain=G_WHOOSH * g)
    fx = hpf(fx, 30.0, 2)
    mixin(fx, "fx", hall=0.27)


def build_all():
    t0 = time.time()
    for fn in (build_pads, build_bass, build_keys, build_lead, build_drums, build_textures, build_fx):
        print("  building", fn.__name__, flush=True)
        fn()
    print("[score] built in %.1fs" % (time.time() - t0), flush=True)


def group_report():
    print("\nPer-section RMS (dBFS) by group, dry pre-master:")
    print("section " + "".join(f"{g:>9s}" for g in GROUP_NAMES) + "     total")
    for (name, b0, b1, f0, f1, desc) in SECTIONS:
        i0, i1 = b0 * SPB, b1 * SPB
        vals = []
        for g in GROUP_NAMES:
            v = rms(GROUP[g][i0:i1])
            vals.append(db(v) if v > 0 else -99.0)
        tot = db(rms(sum(GROUP[g][i0:i1] for g in GROUP_NAMES)))
        print(f"{name:7s} " + "".join(f"{v:9.1f}" for v in vals) + f" {tot:8.1f}")
    print()


# =============================================================================
# QINGDAO master + main
# =============================================================================

END_FADE_START = 43.55
END_FADE_END = 44.42
SILENCE_START = 44.45


def end_fade_env():
    env = np.ones(N, dtype=np.float64)
    i0 = int(round(END_FADE_START * SR))
    i1 = int(round(END_FADE_END * SR))
    x = np.linspace(0.0, 1.0, i1 - i0)
    env[i0:i1] = 0.5 + 0.5 * np.cos(np.pi * x)
    env[i1:] = 0.0
    return env


TARGET_LUFS = -15.0
CEILING = 0.83          # -1.62 dBFS sample ceiling -> true peak guard at -1.5 dBTP


def master(raw, apply_end_fade=True):
    x = hpf(raw, 24.0, 2)
    x = x - x.mean(axis=0, keepdims=True)
    if apply_end_fade:
        x = x * end_fade_env()[:, None]
    info = {}
    x = x * (10.0 ** ((TARGET_LUFS - integrated_lufs(x)) / 20.0))
    drive = 1.08
    x = np.tanh(drive * x) / drive
    x = x * (10.0 ** ((TARGET_LUFS - integrated_lufs(x)) / 20.0))
    info["after_saturation"] = dict(lufs=round(integrated_lufs(x), 3), peak_db=round(float(db(peak(x))), 3),
                                    true_peak_db=round(true_peak_4x(x), 3))
    lim = 0
    for it in range(4):
        pk = peak(x)
        if pk <= CEILING and true_peak_4x(x) <= -1.55:
            break
        if pk > CEILING:
            x, g, ming = limit_lookahead(x, CEILING, look_ms=5.0)
            lim += 1
            info["limiter_min_gain_db"] = round(ming, 2)
            x = x * (10.0 ** ((TARGET_LUFS - integrated_lufs(x)) / 20.0))
        tp = true_peak_4x(x)
        if tp > -1.55 and peak(x) <= CEILING:
            x = x * (10.0 ** ((-1.60 - tp) / 20.0))
            break
    # absolute safety: sample peak and true peak
    if peak(x) > CEILING or true_peak_4x(x) > -1.50:
        tp = true_peak_4x(x)
        x = x * min(CEILING / max(peak(x), 1e-12), 10.0 ** ((-1.55 - tp) / 20.0))
    info["limiter_passes"] = lim
    info["integrated_lufs_own"] = round(integrated_lufs(x), 3)
    info["sample_peak_db"] = round(float(db(peak(x))), 3)
    info["true_peak_4x_db"] = round(true_peak_4x(x), 3)
    info["rms_db"] = round(float(db(rms(x))), 3)
    info["crest_db"] = round(info["sample_peak_db"] - info["rms_db"], 3)
    return x, info


def main(argv=None):
    t_start = time.time()
    print("[score] QINGDAO — 向海而书 / A CAMPUS BY THE SEA", flush=True)
    build_all()
    group_report()

    print("[score] convolving reverb buses ...", flush=True)
    dly = process_delay(SEND_DELAY)
    SEND_HALL[:] += dly * 0.30
    hall_send = hpf(SEND_HALL, 180.0, 2)
    plate_send = hpf(SEND_PLATE, 260.0, 2)
    hall_ir = make_hall_ir(rt60=3.0, length=3.9, hp=190.0, lp=6500.0, seed=771)
    plate_ir = make_plate_ir(rt60=1.05, length=1.6, hp=260.0, lp=8500.0, seed=772)
    hall_wet = signal.fftconvolve(hall_send, hall_ir, mode="full", axes=0)[:N]
    plate_wet = signal.fftconvolve(plate_send, plate_ir, mode="full", axes=0)[:N]
    print("[score] send rms: hall %.1f dB, plate %.1f dB, delay %.1f dB" % (
        db(rms(hall_wet)), db(rms(plate_wet)), db(rms(dly))), flush=True)

    dry = sum(GROUP[g] for g in GROUP_NAMES)
    premix = dry + dly + hall_wet + plate_wet
    print("[score] pre-master rms %.2f dBFS, peak %.2f dBFS, LUFS %.2f" % (
        db(rms(premix)), db(peak(premix)), integrated_lufs(premix)), flush=True)

    x, minfo = master(premix)
    print("[score] master info:", json.dumps(minfo, indent=2), flush=True)

    s0 = int(round(SILENCE_START * SR))
    x[s0:] = 0.0
    write_wav24(OUT_WAV, x)

    probe = run_ffprobe(OUT_WAV)
    ebu = run_ffmpeg_ebur128(OUT_WAV)
    rows = analyze_sections(x)

    with wave.open(str(OUT_WAV), "rb") as w:
        nch, sw, fr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        rawb = w.readframes(nf)
    pcm = np.frombuffer(rawb, dtype=np.uint8).reshape(-1, 3)
    ints = (pcm[:, 0].astype(np.int32) | (pcm[:, 1].astype(np.int32) << 8) |
            (pcm[:, 2].astype(np.int32) << 16))
    ints = np.where(ints >= 0x800000, ints - 0x1000000, ints).reshape(-1, 2)
    pcm2 = ints.astype(np.float64) / 8388607.0
    tail_zero = bool(np.all(ints[s0:] == 0))
    print("[verify] wav: channels %d, sampwidth %d, rate %d, frames %d, duration %.6f" % (
        nch, sw, fr, nf, nf / fr))
    print("[verify] sample peak %.2f dBFS, true peak(4x) %.2f, ffmpeg ebur128: %s" % (
        db(peak(pcm2)), true_peak_4x(pcm2), ebu))
    print("[verify] tail %.2f s zero: %s (rms %.1f)" % (nf / fr - SILENCE_START, tail_zero,
                                                         db(rms(pcm2[s0:]))))
    stream = (probe.get("streams") or [{}])[0]
    fmt = probe.get("format", {})
    print("[verify] ffprobe: codec=%s sr=%s ch=%s bits=%s duration=%s" % (
        stream.get("codec_name"), stream.get("sample_rate"), stream.get("channels"),
        stream.get("bits_per_sample"), fmt.get("duration")))

    analysis = {
        "film": "QINGDAO — 向海而书 / A CAMPUS BY THE SEA",
        "file": str(OUT_WAV),
        "sample_rate": int(fr), "channels": int(nch), "bit_depth": int(sw * 8),
        "frames": int(nf), "duration_seconds": nf / fr,
        "tempo_bpm": BPM, "beats": 72, "beat_seconds": BEAT,
        "sample_peak_dbfs": round(float(db(peak(pcm2))), 3),
        "rms_dbfs": round(float(db(rms(pcm2))), 3),
        "true_peak_4x_dbfs": round(true_peak_4x(pcm2), 3),
        "integrated_lufs_own": round(integrated_lufs(pcm2), 3),
        "ffmpeg_ebur128": ebu,
        "last_tail_zero": tail_zero,
        "silence_from_seconds": SILENCE_START,
        "sections": rows,
        "master": minfo,
        "ffprobe": {"codec_name": stream.get("codec_name"), "sample_rate": stream.get("sample_rate"),
                    "channels": stream.get("channels"), "bits_per_sample": stream.get("bits_per_sample"),
                    "duration": fmt.get("duration"), "size": fmt.get("size")},
    }
    (HERE / "analysis.json").write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    print_section_table(rows)
    print("[score] done in %.1fs -> %s" % (time.time() - t_start, OUT_WAV), flush=True)
    return analysis


if __name__ == "__main__":
    main()
