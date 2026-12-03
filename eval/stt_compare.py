"""Đánh giá Speech-to-Text ElevenLabs Scribe trên bộ audio sale tiếng Việt.

    python eval/stt_compare.py corpus             # tạo audio chuẩn (cần edge-tts)
    python eval/stt_compare.py run --repeats 3     # gọi dịch vụ, có tính phí audio
    python eval/stt_compare.py report             # tổng hợp dữ liệu đã lưu, không gọi mạng

Bộ audio: 12 câu sale, mỗi câu sạch/ồn/điện thoại và 2 đoạn không có lời.
Giá trong kết quả là giả định tại thời điểm đo, không phải báo giá hiện tại.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import get_settings  # noqa: E402
from src.services.elevenlabs_stt import STTError, transcribe_audio_via_elevenlabs  # noqa: E402

OUT = ROOT / "eval" / "results" / "stt_compare"
AUDIO = OUT / "audio"
RAW = OUT / "raw.jsonl"
RATE = 16_000
ELEVENLABS_USD_PER_HOUR = 0.22  # Scribe v2, https://elevenlabs.io/pricing/api
VOICES = {"nu": "vi-VN-HoaiMyNeural", "nam": "vi-VN-NamMinhNeural"}

SENTENCES = [
    ("s01", "ngan", "Dạ em chào anh, em là Minh bên dự án Sunrise Riverside ạ."),
    ("s02", "ngan", "Anh cho em xin năm phút được không ạ?"),
    ("s03", "ngan", "Dạ vâng, em hiểu ạ."),
    ("s04", "vua", "Căn hộ hai phòng ngủ diện tích 68 mét vuông, giá từ 3 tỷ 2 ạ."),
    ("s05", "vua", "Dự án đã có sổ hồng riêng từng căn, bàn giao quý 4 năm 2026."),
    ("s06", "vua", "Ngân hàng hỗ trợ vay tối đa 70% giá trị căn hộ, ân hạn nợ gốc 24 tháng."),
    ("s07", "vua", "Phí quản lý là 15 nghìn đồng một mét vuông mỗi tháng ạ."),
    ("s08", "vua", "Chủ đầu tư cam kết thuê lại với lợi nhuận 8% mỗi năm trong 3 năm đầu."),
    ("s09", "dai", "Dạ anh ơi, nếu anh thanh toán sớm 95% thì được chiết khấu thêm 5%, cộng với ưu đãi tặng gói nội "
                   "thất trị giá 150 triệu, tổng lại anh tiết kiệm được gần 400 triệu so với thanh toán theo tiến độ ạ."),
    ("s10", "dai", "Về pháp lý thì dự án đã có giấy phép xây dựng, đã nghiệm thu phần móng và được ngân hàng Vietcombank "
                   "bảo lãnh tiến độ, nên anh hoàn toàn yên tâm về việc bàn giao đúng hạn ạ."),
    ("s11", "dai", "Vị trí dự án cách trung tâm quận 1 khoảng 15 phút di chuyển, gần trường học quốc tế, bệnh viện và "
                   "trung tâm thương mại, rất phù hợp cho gia đình có con nhỏ như anh chị."),
    ("s12", "dai", "Em gửi anh bảng tính dòng tiền qua Zalo nhé, anh xem thử phương án vay 20 năm, mỗi tháng trả khoảng "
                   "18 triệu, thấp hơn tiền thuê nhà hiện tại của anh ạ."),
]
VARIANTS = ("sach", "on", "dien_thoai")
# Lời chuẩn = câu Edge TTS THỰC SỰ đọc. Chỉ sửa khi cả hai dịch vụ cùng nghe ra một cách đọc khác văn bản gửi TTS
# ở mọi biến thể sạch (TTS tự diễn giải), để không phạt dịch vụ nào vì lỗi của bộ đọc.
SPOKEN: dict[str, str] = {
    "s05": "Dự án đã có sổ hồng riêng từng căn, bàn giao quý tháng tư năm 2026.",  # Edge đọc «quý 4» → «quý tháng tư»
}


# --------------------------------------------------------------------------- #
# Chuẩn hoá văn bản tiếng Việt để tính WER/CER công bằng giữa hai cách viết số
# --------------------------------------------------------------------------- #

DIGITS = "không một hai ba bốn năm sáu bảy tám chín".split()
# Cách viết tương đương → một dạng chung (áp cho cả lời chuẩn lẫn kết quả nên không thiên vị bên nào).
# KHÔNG gộp «lăm» với «năm»: «vay hai mươi năm» (20 năm) khác «vay hai mươi lăm» (25) — gộp sẽ che lỗi số.
CANON = {"ngàn": "nghìn", "lẻ": "linh", "tỉ": "tỷ", "m2": "mét vuông"}
AFTER_MUOI = {"tư": "bốn", "mốt": "một"}  # «hai mươi tư» = «hai mươi bốn», «hai mươi mốt» = «hai mươi một»
TONE_OLD_STYLE = {"òa": "oà", "óa": "oá", "ỏa": "oả", "õa": "oã", "ọa": "oạ", "òe": "oè", "óe": "oé", "ỏe": "oẻ",
                  "õe": "oẽ", "ọe": "oẹ", "ùy": "uỳ", "úy": "uý", "ủy": "uỷ", "ũy": "uỹ", "ụy": "uỵ"}


def _three(n: int, full: bool) -> list[str]:
    hundreds, tens, units = n // 100, n // 10 % 10, n % 10
    out: list[str] = []
    if hundreds or full:
        out += [DIGITS[hundreds], "trăm"]
    if tens == 0:
        if units:
            out += (["linh"] if out else []) + [DIGITS[units]]
    elif tens == 1:
        out += ["mười"] + (["lăm" if units == 5 else DIGITS[units]] if units else [])
    else:
        out += [DIGITS[tens], "mươi"] + (["lăm" if units == 5 else DIGITS[units]] if units else [])
    return out


def number_words(token: str) -> str:
    if "," in token:
        whole, frac = token.split(",", 1)
        return f"{number_words(whole)} phẩy {number_words(frac)}"
    n = int(token)
    if n == 0:
        return "không"
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    words: list[str] = []
    for i in range(len(groups) - 1, -1, -1):
        if groups[i]:
            words += _three(groups[i], full=i < len(groups) - 1) + ([["", "nghìn", "triệu", "tỷ"][i]] if i else [])
    return " ".join(words)


def normalize(text: str) -> list[str]:
    t = unicodedata.normalize("NFC", text.lower())
    for new, old in TONE_OLD_STYLE.items():
        t = t.replace(new, old)
    t = t.replace("%", " phần trăm ").replace("m²", " mét vuông ")
    t = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", t)  # 1.500 → 1500
    t = re.sub(r"\d+(?:,\d+)?", lambda m: f" {number_words(m.group())} ", t)
    t = re.sub(r"[^\w\s]|_", " ", t)
    words = [w for word in t.split() for w in CANON.get(word, word).split()]
    return [AFTER_MUOI.get(w, w) if i and words[i - 1] == "mươi" else w for i, w in enumerate(words)]


NUMBER_WORDS = set(DIGITS) | {"mười", "mươi", "trăm", "nghìn", "triệu", "tỷ", "lăm", "linh", "phẩy", "phần"}


def numbers_of(words: list[str]) -> list[str]:
    """Chuỗi từ chỉ số trong câu — fact-check bắt sai giá/%/thời hạn nên sai một số là sai cả câu."""
    return [w for w in words if w in NUMBER_WORDS]


def edit_distance(ref: list[Any], hyp: list[Any]) -> int:
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1]


# --------------------------------------------------------------------------- #
# Bộ audio
# --------------------------------------------------------------------------- #


def ffmpeg() -> str:
    import imageio_ffmpeg

    return os.environ.get("FFMPEG_BINARY") or imageio_ffmpeg.get_ffmpeg_exe()


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def encode_webm(samples: np.ndarray, path: Path, audio_filter: str = "") -> None:
    """Giống MediaRecorder của Chrome: Opus mono 32 kbps trong WebM."""
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-"]
    if audio_filter:
        cmd += ["-af", audio_filter]
    cmd += ["-c:a", "libopus", "-b:a", "32k", "-ac", "1", str(path)]
    subprocess.run(cmd, input=samples.astype(np.float32).tobytes(), check=True, capture_output=True)


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    spectrum = np.fft.rfft(rng.standard_normal(n))
    spectrum /= np.sqrt(np.maximum(np.arange(len(spectrum)), 1))
    noise = np.fft.irfft(spectrum, n)
    return noise / np.sqrt(np.mean(noise**2))


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2)))


async def _tts(text: str, voice: str, path: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice).save(str(path))


def build_corpus() -> list[dict[str, Any]]:
    AUDIO.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261007)
    pad = np.zeros(int(0.3 * RATE), dtype=np.float32)
    items: list[dict[str, Any]] = []
    for i, (sid, length, text) in enumerate(SENTENCES):
        voice_key = "nu" if i % 2 == 0 else "nam"
        mp3 = AUDIO / f"{sid}_tts.mp3"
        if not mp3.exists():
            asyncio.run(_tts(text, VOICES[voice_key], mp3))
        speech = np.concatenate([pad, decode(mp3), pad])
        speech *= 0.5 / max(1e-6, float(np.max(np.abs(speech))))
        for variant in VARIANTS:
            path = AUDIO / f"{sid}_{variant}.webm"
            if variant == "sach":
                encode_webm(speech, path)
            elif variant == "on":
                noise = pink_noise(len(speech), rng) * rms(speech) / (10 ** (10 / 20))  # SNR 10 dB
                mixed = speech + noise
                encode_webm(mixed / max(1.0, float(np.max(np.abs(mixed)))), path)
            else:
                encode_webm(speech, path, "highpass=f=300,lowpass=f=3400,aresample=8000")
            items.append({"id": f"{sid}_{variant}", "sentence": sid, "length": length, "variant": variant,
                          "voice": voice_key, "text": text, "duration_s": round(len(speech) / RATE, 2),
                          "file": path.name})
    for sid, signal in (("im_lang", rng.standard_normal(3 * RATE) * 0.001),
                        ("tieng_on", pink_noise(3 * RATE, rng) * 0.03)):
        path = AUDIO / f"{sid}.webm"
        encode_webm(signal.astype(np.float32), path)
        items.append({"id": sid, "sentence": sid, "length": "khong_loi", "variant": "khong_loi", "voice": "",
                      "text": "", "duration_s": 3.0, "file": path.name})
    (OUT / "corpus.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã tạo {len(items)} đoạn audio, tổng {sum(x['duration_s'] for x in items):.0f}s → {AUDIO}")
    return items


# --------------------------------------------------------------------------- #
# Gọi dịch vụ
# --------------------------------------------------------------------------- #


def call(provider: str, data: bytes, filename: str) -> dict[str, Any]:
    s = get_settings()
    t0 = time.perf_counter()
    try:
        out = transcribe_audio_via_elevenlabs(data, api_key=s.elevenlabs_api_key, model=s.elevenlabs_stt_model,
                                              filename=filename, word_timestamps=False, timeout=(5.0, 120.0))
    except STTError as e:
        return {"error": f"{type(e).__name__}: {e}"[:300], "roundtrip_ms": int((time.perf_counter() - t0) * 1000)}
    return {"text": str(out.get("text", "")).strip(), "roundtrip_ms": out.get("roundtrip_ms"),
            "server_ms": out.get("latency_ms"), "rejected": out.get("rejected"), "model": out.get("model")}


def run(repeats: int, concurrency: int) -> None:
    providers = ["elevenlabs"]
    items = json.loads((OUT / "corpus.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    with RAW.open("a", encoding="utf-8") as raw:
        def log(row: dict[str, Any]) -> None:
            raw.write(json.dumps(row, ensure_ascii=False) + "\n")
            raw.flush()

        warm = (AUDIO / "s03_sach.webm").read_bytes()
        for p in providers:  # lần gọi đầu mở kết nối TLS — không tính vào thống kê
            log({"provider": p, "id": "warmup", "kind": "warmup", **call(p, warm, "warmup.webm")})
        for rep in range(repeats):
            for k, item in enumerate(items):
                data = (AUDIO / item["file"]).read_bytes()
                order = providers if (rep + k) % 2 == 0 else providers[::-1]  # đổi lượt để mạng lúc đó không thiên vị
                for p in order:
                    res = call(p, data, item["file"])
                    log({"provider": p, "id": item["id"], "kind": "corpus", "repeat": rep, "bytes": len(data),
                         "at": time.strftime("%H:%M:%S"), **res})
                    print(f"[{rep}] {item['id']:<18} {p:<11} {res.get('roundtrip_ms', '-'):>6}ms "
                          f"{(res.get('text') or res.get('error') or '')[:70]}", flush=True)
        if concurrency > 1:
            data = (AUDIO / "s09_sach.webm").read_bytes()
            for p in providers:
                t0 = time.perf_counter()
                with ThreadPoolExecutor(concurrency) as pool:
                    results = list(pool.map(lambda _: call(p, data, "s09_sach.webm"), range(concurrency)))
                wall = int((time.perf_counter() - t0) * 1000)
                for r in results:
                    log({"provider": p, "id": "s09_sach", "kind": "concurrent", "parallel": concurrency,
                         "wall_ms": wall, **r})
                print(f"song song x{concurrency} {p}: {wall}ms", flush=True)


# --------------------------------------------------------------------------- #
# Tổng hợp
# --------------------------------------------------------------------------- #


def pct(values: list[float], q: float) -> float:
    values = sorted(values)
    if not values:
        return float("nan")
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def summarize() -> dict[str, Any]:
    items = {x["id"]: x for x in json.loads((OUT / "corpus.json").read_text(encoding="utf-8"))}
    for item in items.values():
        item["text"] = SPOKEN.get(item["sentence"], item["text"])
    rows = [json.loads(line) for line in RAW.read_text(encoding="utf-8").splitlines() if line.strip()]
    corpus_rows = [r for r in rows if r["kind"] == "corpus"]
    providers = sorted({r["provider"] for r in corpus_rows})
    out: dict[str, Any] = {"providers": {}, "per_sentence": {}, "hallucination": {}, "concurrent": {}}
    for p in providers:
        mine = [r for r in corpus_rows if r["provider"] == p]
        ok = [r for r in mine if "error" not in r]
        speech = [r for r in ok if items[r["id"]]["text"]]
        groups: dict[str, dict[str, Any]] = {}
        for key, select in [("tat_ca", lambda r: True)] + [
            (v, lambda r, v=v: items[r["id"]]["variant"] == v) for v in VARIANTS
        ] + [(f"do_dai_{d}", lambda r, d=d: items[r["id"]]["length"] == d) for d in ("ngan", "vua", "dai")]:
            sel = [r for r in speech if select(r)]
            if not sel:
                continue
            edits = sum(edit_distance(normalize(items[r["id"]]["text"]), normalize(r["text"])) for r in sel)
            ref_words = sum(len(normalize(items[r["id"]]["text"])) for r in sel)
            cedits = sum(edit_distance(list(" ".join(normalize(items[r["id"]]["text"]))), list(" ".join(normalize(r["text"]))))
                         for r in sel)
            ref_chars = sum(len(" ".join(normalize(items[r["id"]]["text"]))) for r in sel)
            lat = [r["roundtrip_ms"] for r in sel]
            audio_s = [items[r["id"]]["duration_s"] for r in sel]
            server = [r["server_ms"] for r in sel if r.get("server_ms") is not None]
            with_numbers = [r for r in sel if re.search(r"\d", items[r["id"]]["text"])]
            numbers_ok = sum(numbers_of(normalize(items[r["id"]]["text"])) == numbers_of(normalize(r["text"]))
                             for r in with_numbers)
            groups[key] = {
                "n": len(sel), "wer": edits / ref_words, "cer": cedits / ref_chars,
                "numbers_ok": numbers_ok / len(with_numbers) if with_numbers else None,
                "p50_ms": pct(lat, 0.5), "p95_ms": pct(lat, 0.95), "mean_ms": statistics.fmean(lat),
                "rtf": sum(lat) / 1000 / sum(audio_s), "server_p50_ms": pct(server, 0.5) if server else None,
                "audio_s_mean": statistics.fmean(audio_s),
            }
        by_clip: dict[str, set[str]] = {}
        by_clip_raw: dict[str, set[str]] = {}
        for r in speech:
            by_clip.setdefault(r["id"], set()).add(" ".join(normalize(r["text"])))
            by_clip_raw.setdefault(r["id"], set()).add(r["text"])
        audio_seconds = sum(items[r["id"]]["duration_s"] for r in mine)
        out["providers"][p] = {
            "calls": len(mine), "errors": len(mine) - len(ok),
            "error_samples": sorted({r["error"][:160] for r in mine if "error" in r})[:5],
            "audio_seconds_sent": round(audio_seconds, 1),
            "elevenlabs_cost_usd": round(audio_seconds / 3600 * ELEVENLABS_USD_PER_HOUR, 4) if p == "elevenlabs" else 0,
            "same_words_every_repeat": f"{sum(len(v) == 1 for v in by_clip.values())}/{len(by_clip)}",
            "same_raw_text_every_repeat": f"{sum(len(v) == 1 for v in by_clip_raw.values())}/{len(by_clip_raw)}",
            "groups": groups,
        }
        out["hallucination"][p] = [
            {"id": r["id"], "text": r["text"], "rejected": r.get("rejected")}
            for r in ok if not items[r["id"]]["text"]
        ]
        for sid in sorted({items[r["id"]]["sentence"] for r in speech}):
            clean = [r for r in speech if r["id"] == f"{sid}_sach"]
            if clean:
                ref = normalize(items[clean[0]["id"]]["text"])
                out["per_sentence"].setdefault(sid, {"text": items[clean[0]["id"]]["text"]})[p] = {
                    "wer": statistics.fmean(edit_distance(ref, normalize(r["text"])) / len(ref) for r in clean),
                    "sample": clean[0]["text"],
                }
        conc = [r for r in rows if r["kind"] == "concurrent" and r["provider"] == p]
        if conc:
            out["concurrent"][p] = {"parallel": conc[0]["parallel"], "wall_ms": conc[0]["wall_ms"],
                                    "errors": sum("error" in r for r in conc),
                                    "max_ms": max(r["roundtrip_ms"] for r in conc)}
    (OUT / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    write_measurements(out)
    return out


def write_measurements(s: dict[str, Any]) -> None:
    names = {"elevenlabs": "ElevenLabs Scribe v2"}
    lines = ["# Số đo thô — STT ElevenLabs", "",
             "Sinh tự động bởi `python eval/stt_compare.py report` từ `raw.jsonl`. Báo cáo: `REPORT.md`.", ""]
    lines += ["| Dịch vụ | Nhóm | n | WER | CER | Giữ đúng số | p50 (ms) | p95 (ms) | RTF | GPU p50 (ms) |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for p, d in s["providers"].items():
        for g, v in d["groups"].items():
            server = f"{v['server_p50_ms']:.0f}" if v["server_p50_ms"] else "—"
            nums = f"{v['numbers_ok']:.0%}" if v["numbers_ok"] is not None else "—"
            lines.append(f"| {names.get(p, p)} | {g} | {v['n']} | {v['wer']:.1%} | {v['cer']:.1%} | {nums} | "
                         f"{v['p50_ms']:.0f} | {v['p95_ms']:.0f} | {v['rtf']:.2f} | {server} |")
    lines += ["", "| Dịch vụ | Lời gọi | Lỗi | Audio đã gửi (s) | Chi phí ElevenLabs (USD) | Cùng chữ mọi lần | "
              "Cùng nguyên văn (kể cả dấu câu) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for p, d in s["providers"].items():
        lines.append(f"| {names.get(p, p)} | {d['calls']} | {d['errors']} | {d['audio_seconds_sent']} | "
                     f"{d['elevenlabs_cost_usd']} | {d['same_words_every_repeat']} | {d['same_raw_text_every_repeat']} |")
    lines += ["", "## Đoạn không có lời (mong đợi: rỗng)", ""]
    for p, rows in s["hallucination"].items():
        for r in rows:
            lines.append(f"- {names.get(p, p)} · `{r['id']}` → \"{r['text']}\" (rejected={r['rejected']})")
    lines += ["", "## Từng câu (biến thể sạch)", "", "| Câu | ElevenLabs WER | Lời chuẩn |", "|---|---:|---|"]
    for sid, v in s["per_sentence"].items():
        el = v.get("elevenlabs", {})
        lines.append(f"| {sid} | {el.get('wer', float('nan')):.0%} | {v['text']} |")
    lines += ["", "## Bản chép lời mẫu (biến thể sạch, lần 1)", ""]
    for sid, v in s["per_sentence"].items():
        lines.append(f"- **{sid}** chuẩn: {v['text']}")
        for p in ("elevenlabs",):
            if p in v:
                lines.append(f"  - {names[p]}: {v[p]['sample']}")
    if s["concurrent"]:
        lines += ["", "## Gửi song song", "", "| Dịch vụ | Số yêu cầu | Tổng thời gian (ms) | Chậm nhất (ms) | Lỗi |",
                  "|---|---:|---:|---:|---:|"]
        for p, c in s["concurrent"].items():
            lines.append(f"| {names.get(p, p)} | {c['parallel']} | {c['wall_ms']} | {c['max_ms']} | {c['errors']} |")
    (OUT / "measurements.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("corpus")
    r = sub.add_parser("run")
    r.add_argument("--repeats", type=int, default=3)
    r.add_argument("--concurrency", type=int, default=4)
    sub.add_parser("report")
    args = ap.parse_args()
    if args.cmd == "corpus":
        build_corpus()
    elif args.cmd == "run":
        if not (OUT / "corpus.json").exists():
            build_corpus()
        run(args.repeats, args.concurrency)
        summarize()
    else:
        summarize()
    print(f"→ {OUT}")


if __name__ == "__main__":
    main()
