from src.models.turn import ClientClock, SpeechSegment
from src.services.timing import compute_timing

# Khách dứt câu ở offset 500ms trên trục thời gian của file audio.
CLOCK = ClientClock(t_customer_start=995_000.0, t_customer_end=1_000_500.0, t_record_start=1_000_000.0)


def seg(start_ms: int, end_ms: int) -> SpeechSegment:
    return SpeechSegment(start_ms=start_ms, end_ms=end_ms)


def test_latency_speech_and_pauses():
    timing = compute_timing([seg(1700, 2500), seg(3800, 4200)], CLOCK)
    assert timing.latency_ms == 1200
    assert timing.first_speech_ms == 1700
    assert timing.speech_ms == 1200
    assert [(p.start_ms, p.dur_ms) for p in timing.pauses] == [(2500, 1300)]


def test_segment_ending_before_customer_end_is_ignored():
    timing = compute_timing([seg(0, 400), seg(1700, 2500)], CLOCK)
    assert timing.first_speech_ms == 1700
    assert timing.speech_ms == 800


def test_speech_overlapping_customer_gives_negative_latency():
    timing = compute_timing([seg(300, 2000)], CLOCK)
    assert timing.latency_ms == -200


def test_gaps_shorter_than_threshold_are_not_pauses():
    timing = compute_timing([seg(600, 1000), seg(1900, 2500)], CLOCK)
    assert timing.pauses == []


def test_no_speech():
    timing = compute_timing([], CLOCK)
    assert timing.latency_ms is None
    assert timing.speech_ms == 0
