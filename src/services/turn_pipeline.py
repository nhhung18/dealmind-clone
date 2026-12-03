"""Khối 2 + Fusion của Khối 3: audio → WAV → kiểm tra chất lượng → VAD → timing; ASR; fuse."""

import logging
from pathlib import Path

from src.config import Settings
from src.models.turn import ClientMetrics, FusedTurnData, TimingMetrics
from src.services.asr import ASRInput, ASRRouter, build_asr_router
from src.services.audio_processor import AudioProcessingError, AudioProcessor, DecodedAudio
from src.services.fusion import fuse_turn
from src.services.timing import compute_timing
from src.services.vad import SileroVAD, VADError, VoiceActivityDetector

logger = logging.getLogger(__name__)


class TurnPipeline:
    def __init__(
        self,
        audio_processor: AudioProcessor,
        vad: VoiceActivityDetector | None,
        asr_router: ASRRouter,
        min_pause_ms: int = 1000,
    ):
        self.audio_processor = audio_processor
        self.vad = vad
        self.asr_router = asr_router
        self.min_pause_ms = min_pause_ms

    def process(self, metrics: ClientMetrics, audio_path: Path, customer_text: str | None = None) -> FusedTurnData:
        """Chạy đồng bộ (ffmpeg + torch đều chặn CPU); endpoint gọi hàm này qua threadpool."""
        diagnostics: list[str] = []

        decoded: DecodedAudio | None = None
        try:
            decoded = self.audio_processor.to_wav(audio_path, audio_path.parent / "decoded_16k.wav")
        except AudioProcessingError as e:
            diagnostics.append(f"audio: {e}")

        timing = self._run_vad(decoded, metrics, diagnostics) if decoded is not None else None

        asr = self.asr_router.transcribe(
            ASRInput(
                original_path=audio_path,
                wav_path=decoded.wav_path if decoded else None,
                duration_ms=decoded.duration_ms if decoded else metrics.audio.duration_ms,
            )
        )
        diagnostics.extend(f"asr: {err}" for err in asr.errors)

        return fuse_turn(
            metrics=metrics,
            timing=timing,
            asr=asr,
            audio_duration_ms=decoded.duration_ms if decoded else metrics.audio.duration_ms,
            customer_text=customer_text,
            diagnostics=diagnostics,
        )

    def _run_vad(self, decoded: DecodedAudio, metrics: ClientMetrics, diagnostics: list[str]) -> TimingMetrics | None:
        if self.vad is None:
            diagnostics.append("vad: model chưa nạp được lúc startup")
            return None

        quality = self.audio_processor.assess_quality(decoded.samples, decoded.sample_rate)
        if not quality.ok:
            diagnostics.append("audio quality: " + "; ".join(quality.issues))
            return None

        try:
            segments = self.vad.detect(decoded.samples, decoded.sample_rate)
        except VADError as e:
            diagnostics.append(f"vad: {e}")
            return None
        return compute_timing(segments, metrics.clock, self.min_pause_ms)


def build_turn_pipeline(settings: Settings) -> TurnPipeline:
    audio_processor = AudioProcessor(
        ffmpeg_binary=settings.ffmpeg_binary,
        timeout_s=settings.ffmpeg_timeout_s,
        min_level_dbfs=settings.audio_min_level_dbfs,
        max_clipping_ratio=settings.audio_max_clipping_ratio,
        min_snr_db=settings.audio_min_snr_db,
    )
    try:
        vad: VoiceActivityDetector | None = SileroVAD(
            threshold=settings.vad_threshold,
            min_speech_ms=settings.vad_min_speech_ms,
            min_silence_ms=settings.vad_min_silence_ms,
            speech_pad_ms=settings.vad_speech_pad_ms,
            torch_threads=settings.vad_torch_threads,
        )
    except Exception:  # app vẫn chạy được; mọi lượt sẽ bị gắn vad_skipped
        logger.exception("Không nạp được Silero VAD")
        vad = None
    return TurnPipeline(
        audio_processor=audio_processor,
        vad=vad,
        asr_router=build_asr_router(settings.asr_primary, settings.asr_secondary),
        min_pause_ms=settings.min_pause_ms,
    )
