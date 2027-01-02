"""Transcribe the provided Sound recordings to the existing monophonic note format.

Requires numpy and scipy. This extracts notes from the recordings; it does not
generate new notes or fill in gaps. Inspect the result against the source audio.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks, resample_poly, stft


def transcribe(path):
    with wave.open(str(path), "rb") as w:
        rate, channels = w.getframerate(), w.getnchannels()
        if w.getsampwidth() != 2:
            raise ValueError("16-bit PCM WAV required")
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, channels).mean(axis=1) / 32768
    audio = resample_poly(audio, 1, 4)
    rate //= 4
    freq, times, spectrum = stft(audio, fs=rate, nperseg=1024, noverlap=904, boundary=None)
    mag = np.abs(spectrum)
    band = (freq >= 350) & (freq <= 2800)
    m = mag[band]
    flux = np.maximum(0, np.diff(m, axis=1, prepend=m[:, :1])).sum(axis=0)
    rms = np.sqrt(np.mean(m * m, axis=0))
    peaks, _ = find_peaks(flux, distance=14, prominence=max(float(flux.max()) * .035, .00001))
    peaks = [int(p) for p in peaks if rms[p] > rms.max() * .025]
    notes = []
    for p in peaks:
        start = int((times[p] + .025) * rate)
        sample = audio[start:start + int(.16 * rate)]
        if len(sample) < 1024:
            continue
        nfft = 16384
        amp = np.abs(np.fft.rfft(sample * np.hanning(len(sample)), n=nfft))
        hz = np.fft.rfftfreq(nfft, 1 / rate)
        valid = (hz >= 350) & (hz <= 2800)
        k = np.flatnonzero(valid)[np.argmax(amp[valid])]
        pitch = round(69 + 12 * np.log2(hz[k] / 440))
        t = max(0, round(float(times[p]) - .025, 3))
        if notes and t - notes[-1][0] < .12:
            continue
        notes.append([t, int(pitch), 90, 1])
    return notes


if __name__ == "__main__":
    for name in sys.argv[1:]:
        events = transcribe(Path(name))
        print(json.dumps({"file": name, "notes": events}, ensure_ascii=False))
