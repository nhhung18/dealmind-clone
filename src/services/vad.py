"""Silero VAD — nạp model một lần lúc startup, dùng chung cho mọi request."""

import threading
from typing import Protocol

import numpy as np
import torch
from silero_vad import get_speech_timestamps, load_silero_vad

from src.models.turn import SpeechSegment


class VADError(Exception):
    """VAD chạy lỗi. Pipeline bắt lỗi này và gắn degraded mode vad_skipped."""


class VoiceActivityDetector(Protocol):
    def detect(self, samples: np.ndarray, sample_rate: int) -> list[SpeechSegment]: ...


class SileroVAD:
    def __init__(
        self,
        threshold: float = 0.5,
        min_speech_ms: int = 250,
        min_silence_ms: int = 100,
        speech_pad_ms: int = 30,
        torch_threads: int = 1,
    ):
        torch.set_num_threads(torch_threads)
        self._model = load_silero_vad()
        self._threshold = threshold
        self._min_speech_ms = min_speech_ms
        self._min_silence_ms = min_silence_ms
        self._speech_pad_ms = speech_pad_ms
        # Model giữ trạng thái RNN bên trong nên không được gọi song song từ nhiều thread.
        self._lock = threading.Lock()
        # Lần gọi đầu của TorchScript chậm hơn hẳn; chạy nháp để request đầu tiên không chịu độ trễ đó.
        self.detect(np.zeros(8_000, dtype=np.float32), 16_000)

    def detect(self, samples: np.ndarray, sample_rate: int) -> list[SpeechSegment]:
        try:
            with self._lock:
                stamps = get_speech_timestamps(
                    torch.from_numpy(samples),
                    self._model,
                    sampling_rate=sample_rate,
                    threshold=self._threshold,
                    min_speech_duration_ms=self._min_speech_ms,
                    min_silence_duration_ms=self._min_silence_ms,
                    speech_pad_ms=self._speech_pad_ms,
                )
        except Exception as e:  # lỗi từ torch/model không có kiểu cố định
            raise VADError(f"Silero VAD lỗi: {e}") from e
        return [
            SpeechSegment(start_ms=round(s["start"] * 1000 / sample_rate), end_ms=round(s["end"] * 1000 / sample_rate))
            for s in stamps
        ]
