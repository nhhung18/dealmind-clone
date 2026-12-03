import numpy as np

from src.services.vad import SileroVAD


def test_silero_loads_and_finds_no_speech_in_silence():
    vad = SileroVAD()
    assert vad.detect(np.zeros(16_000, dtype=np.float32), 16_000) == []
