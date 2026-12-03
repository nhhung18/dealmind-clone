"""Tính chỉ số thời gian của một lượt nói từ speech segments (VAD) và mốc thời gian client."""

from collections.abc import Sequence
from itertools import pairwise

from src.models.turn import ClientClock, Pause, SpeechSegment, TimingMetrics


def compute_timing(segments: Sequence[SpeechSegment], clock: ClientClock, min_pause_ms: int = 1000) -> TimingMetrics:
    """latency_ms = (t_record_start + first_speech_ms) - t_customer_end.

    Segment kết thúc trước khi khách dứt câu là tiếng persona lọt vào mic hoặc tạp âm, nên bị bỏ.
    Segment vắt qua thời điểm khách dứt câu vẫn được tính, cho latency âm (sale nói chen).
    """
    customer_end_offset_ms = clock.t_customer_end - clock.t_record_start
    sale_segments = sorted((s for s in segments if s.end_ms > customer_end_offset_ms), key=lambda s: s.start_ms)
    if not sale_segments:
        return TimingMetrics()

    first_speech_ms = sale_segments[0].start_ms
    pauses = [
        Pause(start_ms=prev.end_ms, dur_ms=cur.start_ms - prev.end_ms)
        for prev, cur in pairwise(sale_segments)
        if cur.start_ms - prev.end_ms >= min_pause_ms
    ]
    return TimingMetrics(
        latency_ms=round(clock.t_record_start + first_speech_ms - clock.t_customer_end),
        first_speech_ms=first_speech_ms,
        speech_ms=sum(s.end_ms - s.start_ms for s in sale_segments),
        pauses=pauses,
        speech_segments=sale_segments,
    )
