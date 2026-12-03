import io
import wave

import numpy as np


def make_wav_bytes(
    parts: list[tuple[float, float]], sample_rate: int = 16_000, channels: int = 1, freq_hz: float = 220.0
) -> bytes:
    """parts: [(số giây, biên độ)] — biên độ 0 là im lặng, > 0 là sóng sin."""
    chunks = []
    for seconds, amplitude in parts:
        t = np.arange(int(seconds * sample_rate)) / sample_rate
        chunks.append(amplitude * np.sin(2 * np.pi * freq_hz * t))
    pcm = (np.clip(np.concatenate(chunks), -1, 1) * 32767).astype("<i2")
    if channels > 1:
        pcm = np.repeat(pcm[:, None], channels, axis=1).ravel()

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()
