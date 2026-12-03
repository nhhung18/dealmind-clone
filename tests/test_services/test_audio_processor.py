import numpy as np
import pytest

from src.services.audio_processor import TARGET_SAMPLE_RATE, AudioProcessingError, AudioProcessor
from tests.audio_utils import make_wav_bytes

processor = AudioProcessor()


def test_to_wav_resamples_to_16k_mono(tmp_path):
    src = tmp_path / "in.wav"
    src.write_bytes(make_wav_bytes([(1.0, 0.3)], sample_rate=44_100, channels=2))
    decoded = processor.to_wav(src, tmp_path / "out.wav")
    assert decoded.sample_rate == TARGET_SAMPLE_RATE
    assert decoded.samples.ndim == 1
    assert abs(decoded.duration_ms - 1000) <= 20


def test_corrupt_audio_raises(tmp_path):
    src = tmp_path / "in.webm"
    src.write_bytes(b"definitely not audio")
    with pytest.raises(AudioProcessingError):
        processor.to_wav(src, tmp_path / "out.wav")


def test_quality_ok_for_speech_with_silence():
    samples = np.concatenate([np.zeros(8000), 0.3 * np.sin(np.arange(32000) / 10), np.zeros(8000)]).astype(np.float32)
    assert processor.assess_quality(samples, TARGET_SAMPLE_RATE).ok


def test_quality_flags_muted_mic():
    quality = processor.assess_quality(np.zeros(16000, dtype=np.float32), TARGET_SAMPLE_RATE)
    assert any("quá nhỏ" in issue for issue in quality.issues)


def test_quality_flags_constant_noise():
    noise = np.random.default_rng(0).normal(0, 0.1, 32000).astype(np.float32)
    quality = processor.assess_quality(noise, TARGET_SAMPLE_RATE)
    assert any("ồn" in issue for issue in quality.issues)
