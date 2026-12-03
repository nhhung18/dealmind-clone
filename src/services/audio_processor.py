"""Decode audio WebM/Opus từ trình duyệt sang WAV 16kHz mono và kiểm tra chất lượng thu âm."""

import shutil
import subprocess
import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

TARGET_SAMPLE_RATE = 16_000
_QUALITY_FRAME_MS = 30
_EPS = 1e-10


class AudioProcessingError(Exception):
    """Audio không decode được. Pipeline bắt lỗi này để skip VAD thay vì trả 500."""


@lru_cache
def resolve_ffmpeg(configured: str = "") -> str:
    """Ưu tiên: đường dẫn cấu hình → ffmpeg trên PATH → binary đóng gói trong imageio-ffmpeg."""
    if configured:
        return configured
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    try:
        import imageio_ffmpeg
    except ImportError as e:
        raise AudioProcessingError("Không tìm thấy ffmpeg: cài ffmpeg vào PATH hoặc `pip install imageio-ffmpeg`") from e
    return imageio_ffmpeg.get_ffmpeg_exe()


def read_wav(path: Path) -> np.ndarray:
    """Đọc WAV PCM16 mono thành mảng float32 trong [-1, 1]."""
    try:
        with wave.open(str(path), "rb") as wf:
            if wf.getsampwidth() != 2 or wf.getnchannels() != 1:
                raise AudioProcessingError(
                    f"WAV phải là PCM16 mono, nhận {wf.getsampwidth() * 8}-bit {wf.getnchannels()} kênh"
                )
            frames = wf.readframes(wf.getnframes())
    except (wave.Error, EOFError) as e:
        raise AudioProcessingError(f"WAV hỏng: {e}") from e
    return np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0


@dataclass(frozen=True)
class DecodedAudio:
    wav_path: Path
    samples: np.ndarray
    sample_rate: int

    @property
    def duration_ms(self) -> int:
        return round(len(self.samples) * 1000 / self.sample_rate)


@dataclass(frozen=True)
class AudioQuality:
    level_dbfs: float
    clipping_ratio: float
    snr_db: float
    issues: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.issues


class AudioProcessor:
    def __init__(
        self,
        ffmpeg_binary: str = "",
        timeout_s: float = 30.0,
        min_level_dbfs: float = -45.0,
        max_clipping_ratio: float = 0.01,
        min_snr_db: float = 10.0,
    ):
        self._ffmpeg_binary = ffmpeg_binary
        self._timeout_s = timeout_s
        self._min_level_dbfs = min_level_dbfs
        self._max_clipping_ratio = max_clipping_ratio
        self._min_snr_db = min_snr_db

    def to_wav(self, src: Path, dst: Path) -> DecodedAudio:
        cmd = [
            resolve_ffmpeg(self._ffmpeg_binary),
            "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-i", str(src),
            "-vn", "-ac", "1", "-ar", str(TARGET_SAMPLE_RATE), "-c:a", "pcm_s16le",
            str(dst),
        ]  # fmt: skip
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=self._timeout_s, check=False)
        except subprocess.TimeoutExpired as e:
            raise AudioProcessingError(f"ffmpeg chạy quá {self._timeout_s:.0f}s") from e
        except OSError as e:
            raise AudioProcessingError(f"Không chạy được ffmpeg: {e}") from e
        if result.returncode != 0:
            lines = result.stderr.decode("utf-8", errors="replace").strip().splitlines()
            raise AudioProcessingError(f"ffmpeg không decode được: {lines[-1] if lines else f'exit {result.returncode}'}")

        samples = read_wav(dst)
        if samples.size == 0:
            raise AudioProcessingError("Audio rỗng sau khi decode")
        return DecodedAudio(wav_path=dst, samples=samples, sample_rate=TARGET_SAMPLE_RATE)

    def assess_quality(self, samples: np.ndarray, sample_rate: int) -> AudioQuality:
        """Ước lượng nhanh trên frame 30ms: mức tiếng (p90), tỷ lệ clipping, SNR ≈ p90/p10 năng lượng frame."""
        frame_len = sample_rate * _QUALITY_FRAME_MS // 1000
        n_frames = len(samples) // frame_len
        if n_frames == 0:
            return AudioQuality(level_dbfs=-np.inf, clipping_ratio=0.0, snr_db=0.0, issues=("audio ngắn hơn 30ms",))

        frame_rms = np.sqrt(np.mean(samples[: n_frames * frame_len].reshape(n_frames, frame_len) ** 2, axis=1))
        signal, noise = np.percentile(frame_rms, 90), np.percentile(frame_rms, 10)
        level_dbfs = float(20 * np.log10(signal + _EPS))
        snr_db = float(20 * np.log10((signal + _EPS) / (noise + _EPS)))
        clipping_ratio = float(np.mean(np.abs(samples) >= 0.999))

        issues = []
        if level_dbfs < self._min_level_dbfs:
            issues.append(f"tiếng quá nhỏ hoặc mic tắt ({level_dbfs:.1f} dBFS < {self._min_level_dbfs} dBFS)")
        if clipping_ratio > self._max_clipping_ratio:
            issues.append(f"bị clipping {clipping_ratio:.1%}")
        if snr_db < self._min_snr_db:
            issues.append(f"ồn nền cao (SNR ≈ {snr_db:.1f} dB < {self._min_snr_db} dB)")
        return AudioQuality(level_dbfs=level_dbfs, clipping_ratio=clipping_ratio, snr_db=snr_db, issues=tuple(issues))
