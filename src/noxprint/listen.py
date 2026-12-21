"""The trip as a tone: the pitch follows NOx, one octave for each doubling, and an alarm sounds rough."""

import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

RATE, SECONDS = 22050, 8


def tone(times, hit):
    """Sound samples for NOx as a multiple of usual. 220 Hz is the usual level."""
    at = np.linspace(0, len(times) - 1, RATE * SECONDS)
    pitch = 220 * np.clip(np.interp(at, np.arange(len(times)), times), 0.25, 16)
    turns = np.cumsum(pitch) / RATE
    smooth, rough = np.sin(2 * np.pi * turns), np.sign(np.sin(2 * np.pi * turns)) * 0.5
    sound = np.where(np.asarray(hit)[at.round().astype(int)], rough, smooth)
    edge = np.minimum(1, np.minimum(np.arange(len(sound)), np.arange(len(sound))[::-1]) / (RATE * 0.05))
    return (sound * edge * 0.3 * 32767).astype("<i2")


def play(times, hit):
    """Play it on Windows and return at once."""
    path = Path(tempfile.gettempdir()) / "NOxPrint tone.wav"
    stop()  # Windows keeps the file open while it plays
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(tone(times, hit).tobytes())
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)


def stop():
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(None, 0)
