"""Dịch bộ SalesLLM-10k (hội thoại bán hàng tiếng Trung) sang tiếng Việt, có kiểm tra tự động.

Nguồn: https://github.com/Bairong-Xdynamics/Benchmarking-LLM-Realistic-Selling-Skill (giấy phép MIT theo README).
File nguồn nằm ở thư mục gốc dự án, KHÔNG commit (161 MB, đã gitignore).

Cách dịch — theo từng bản ghi, một lệnh gọi model:
  * Dịch: lời thoại (`messages`), hồ sơ khách (nghề nghiệp, nơi ở, động lực, nỗi lo, tiêu chí, kênh ưa thích),
    thông tin sản phẩm và lý do phù hợp (`alignment_reason`). Cùng một lệnh gọi nên tên sản phẩm, xưng hô và
    thuật ngữ nhất quán trong cả bản ghi. Bảng thuật ngữ: eval/datasets/selling_skill_vi/glossary.json.
  * KHÔNG dịch lại hai system prompt (54,7 triệu ký tự, 10.000 bản ghi chỉ dùng 1 mẫu prompt cho mỗi vai):
    dựng lại từ mẫu tiếng Việt (templates/*_vi.txt) với các ô điền đã dịch. `selftest` chứng minh mẫu tiếng Anh
    dựng lại khớp từng byte với bản gốc ở 9.998/10.000 bản ghi (2 bản ghi còn lại thiếu hồ sơ khách).
  * Kiểm tra tự động mỗi bản dịch: đủ số lượt, không sót chữ Hán, mọi con số Ả Rập trong nguồn còn trong bản dịch
    (bỏ qua dấu chấm/phẩy), tỉ lệ độ dài hợp lý. Lỗi thì gọi lại một lần kèm danh sách lỗi.

    python eval/translate_selling_vi.py selftest        # kiểm chứng cách dựng prompt / tách hồ sơ khách
    python eval/translate_selling_vi.py select          # chọn 100 ca cố định → datasets/selling_skill_vi/selected_100.json
    D=eval/datasets/selling_skill_vi
    python eval/translate_selling_vi.py run --model gpt-4.1 --ids-file $D/selected_100.json --out $D/gold100/translated.jsonl
    python eval/translate_selling_vi.py judge  --input $D/gold100/translated.jsonl --out $D/gold100/judge.jsonl
    python eval/translate_selling_vi.py repair --translated $D/gold100/translated.jsonl --judged $D/gold100/judge.jsonl --out $D/gold100/repaired.jsonl
    python eval/translate_selling_vi.py judge  --input $D/gold100/repaired.jsonl --out $D/gold100/judge_repaired.jsonl
    python eval/translate_selling_vi.py finalize --translated … --judged … --repaired … --judged-repaired … --out $D/selling_skill_vi_100.jsonl

Dịch bằng mô hình mã nguồn mở, không dùng GPT (TRANSLATE_STRATEGY=mt, LLM_BASE_URL = máy chủ vLLM):
  Hunyuan-MT-7B là mô hình dịch máy thuần — không nhận chỉ thị — nên kiểm soát ở NGUỒN rồi kiểm tra ở ĐẦU RA:
  * Trước khi dịch: khai triển 万/千 thành số đầy đủ; ghim tiền (块/元 → tệ), đại từ xưng hô theo tuổi/giới khách,
    lời chào, từ gọi thân tộc, và thuật ngữ glossary ĐÚNG DANH MỤC (定期 = «có kỳ hạn» ở ngân hàng, «định kỳ» ở hàng hóa).
  * Sau khi dịch: «N đồng» → «N tệ» khi N có trong nguồn; chuẩn hóa đại từ «tôi/bạn/quý khách».
  * Kiểm tra từng tin (thêm vào các kiểm tra trên): tiền bị đổi sang đồng/đô la, khách tự xưng «em»,
    活期/定期 phải ra «không kỳ hạn/có kỳ hạn». Lỗi thì dịch lại tối đa 3 lần với nhiệt độ tăng dần.
  Chạy trên GPU Kaggle: eval/kaggle_job.py (notebook kaggle/mt_job.py), rồi gom bản cuối + chỉ số kiểm định:
    python eval/translate_selling_vi.py package --translated $D/kaggle_out/translated.jsonl \\
        --out $D/selling_skill_vi_100.json --qa-out $D/qa_100.json   # JSON thụt lề, dễ đọc
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Hai đường dẫn đổi được bằng biến môi trường để chạy trên Kaggle, nơi dữ liệu nằm trong /kaggle/input/…
SOURCE = Path(os.environ.get("SELLING_SOURCE") or
              ROOT / "gen_conversations_dual_test_ep-20251018104241-rhcl7_minimal_10000_20251020105636.jsonl")
DIR = Path(os.environ.get("SELLING_DIR") or ROOT / "eval" / "datasets" / "selling_skill_vi")
# LLM_BASE_URL: dịch bằng mô hình mã nguồn mở chạy trong máy chủ tương thích OpenAI (vLLM), không dùng GPT.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL")
# chat = mô hình ngôn ngữ nhận chỉ thị (JSON, thuật ngữ trong prompt); mt = mô hình dịch máy thuần (Hunyuan-MT)
STRATEGY = os.environ.get("TRANSLATE_STRATEGY", "chat")
GLOSSARY = json.loads((DIR / "glossary.json").read_text(encoding="utf-8"))
TEMPLATES = {name: (DIR / "templates" / f"{name}.txt").read_text(encoding="utf-8")
             for name in ("user_en", "sale_en", "user_vi", "sale_vi")}
HAN = re.compile(r"[一-鿿]")
SECTIONS = ("basic_info", "motivations", "pain_points", "decision_factors", "communication_preferences", "language")
PROFILE_FIELDS = ("motivations", "pain_points", "decision_factors", "communication_preferences")
CHUNK_CHARS = 3500
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "gpt-4.1")
LONG_PRODUCT_CHARS = 6000
# USD / 1M token: input, cached input, output — cùng bảng với eval/llm_cost.py (đọc 29/09/2026); gpt-4o-mini là giá công bố.
PRICES = {"gpt-4.1": (2.00, 0.50, 8.00), "gpt-4.1-mini": (0.40, 0.10, 1.60), "gpt-4.1-nano": (0.10, 0.025, 0.40),
          "gpt-4o-mini": (0.15, 0.075, 0.60), "gpt-5.6-luna": (0.20, 0.02, 1.20)}


# --------------------------------------------------------------------------- #
# Nguồn và hồ sơ khách
# --------------------------------------------------------------------------- #

def load_source(ids: set[str] | None = None, limit: int | None = None):
    n = 0
    with SOURCE.open(encoding="utf-8") as fh:
        for line in fh:
            record = json.loads(line)
            if ids is not None and record["id"] not in ids:
                continue
            yield record
            n += 1
            if limit is not None and n >= limit:
                return


# Tiêu đề lỗi do bước sinh dữ liệu gốc (dịch dở dang): cùng nghĩa với `decision_factors`
HEADER_ALIASES = {"决策因素": "decision_factors", "决策_factors": "decision_factors", "决策factors": "decision_factors"}


def parse_person(text: str | None) -> dict[str, str] | None:
    """`person_info` = các mục «tiêu đề\\ngiá trị» nối nhau. None nếu không đúng cấu trúc.

    Chấp nhận tiêu đề có khoảng trắng thừa và ba biến thể tiếng Trung/lai của `decision_factors`; giữ thứ tự mục gốc.
    """
    if not text:
        return None
    sections: dict[str, list[str]] = {}
    current = None
    for line in text.split("\n"):
        header = HEADER_ALIASES.get(line.strip(), line.strip())
        if header in SECTIONS and header not in sections:
            current = header
            sections[header] = []
        elif current is not None:
            sections[current].append(line)
    parsed = {key: "\n".join(value).strip() for key, value in sections.items()}
    return parsed if "basic_info" in parsed and all(f in parsed for f in PROFILE_FIELDS) else None


def rebuild_person(sections: dict[str, str]) -> str:
    return "\n".join(f"{key}\n{value}" for key, value in sections.items())


def basic_info(sections: dict[str, str]) -> dict[str, Any]:
    """JSON hồ sơ cơ bản; một số bản ghi gốc bị cắt cụt (thiếu `}`) nên có đường dự phòng đọc từng trường bằng regex."""
    raw = sections["basic_info"]
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {k: m.group(1) for k in ("age_group", "gender", "location", "occupation")
                if (m := re.search(rf'"{k}":\s*"((?:[^"\\]|\\.)*)"', raw))}


def age_floor(age_group: Any) -> int | None:
    m = re.search(r"\d+", str(age_group or ""))
    return int(m.group()) if m else None


def address_words(age_group: Any, gender: Any) -> dict[str, str]:
    """Đại từ xưng hô cố định cho cả bản ghi, theo tuổi/giới của khách.

    title = sale gọi khách · sale_self = sale tự xưng · customer_self = khách tự xưng · calls_sale = khách gọi sale.
    """
    age, female = age_floor(age_group), str(gender).lower() == "female"
    if age is not None and age >= 60:
        return {"title": "bác", "sale_self": "cháu", "customer_self": "bác", "calls_sale": "cháu"}
    if age is not None and age >= 50:
        word = "cô" if female else "chú"
        return {"title": word, "sale_self": "cháu", "customer_self": word, "calls_sale": "cháu"}
    return {"title": "chị" if female else "anh", "sale_self": "em", "customer_self": "tôi", "calls_sale": "em"}


def address_rule(age_group: Any, gender: Any) -> str:
    """Quy tắc xưng hô bằng lời, đưa vào prompt của mô hình ngôn ngữ."""
    w = address_words(age_group, gender)
    return (f"Salesperson calls the customer '{w['title']}' and refers to self as '{w['sale_self']}'; customer refers to self "
            f"as '{w['customer_self']}' (or 'tôi') and calls the salesperson '{w['calls_sale']}'.")


KINSHIP_BEFORE_YOU = re.compile(r"(?:叔叔|阿姨|大爷|大妈|大叔|大哥|大姐|姐姐|哥哥|老师|先生|女士|老板|亲爱的)(?=[您你])")
_KIN = r"(?:叔叔|阿姨|大爷|大妈|大叔|大哥|大姐)"
# Hô gọi: đầu câu/sau dấu câu, theo sau là 您/你/dấu câu — «阿姨，…», «阿姨/叔叔您好». Không đụng «孩子的阿姨» (người thứ ba).
KINSHIP_VOCATIVE = re.compile(rf"(?:^|(?<=[，。！？!?,.\s~～、：:；;]))({_KIN}(?:[/、]{_KIN})*)(?=[您你，,！!。：:~～\s；;]|$)", re.M)


def pin_pronouns(text: str, role: str, w: dict[str, str]) -> str:
    """Thay đại từ tiếng Trung bằng đại từ tiếng Việt đã chốt TRƯỚC khi đưa vào mô hình dịch máy.

    Mô hình dịch máy không nhận chỉ thị «xưng hô thế nào», và tự chọn 您 → quý khách/bạn/anh chị tùy câu. Giữ nguyên
    từ Latin trong câu nguồn là điều chúng làm tốt, nên ghim đại từ ở nguồn cho cả bản ghi nhất quán.
    """
    if role == "assistant":  # sale nói
        # «阿姨，…» → «cô，…»; «叔叔您…» → «您…»: không thì ra «Dì ơi/chú bác» lệch với đại từ đã chốt theo tuổi
        text = KINSHIP_VOCATIVE.sub(lambda m: "" if text[m.end():m.end() + 1] in "您你" else w["title"], text)
        text = KINSHIP_BEFORE_YOU.sub("", text)
        pairs = [("您好", f"Chào {w['title']}"), ("你好", f"Chào {w['title']}"),
                 ("我们", f"bên {w['sale_self']}"), ("咱们", f"bên {w['sale_self']}"), ("您们", w["title"]), ("你们", w["title"]),
                 ("您", w["title"]), ("你", w["title"]), ("我", w["sale_self"])]
    else:  # khách nói
        pairs = [("您好", f"Chào {w['calls_sale']}"), ("你好", f"Chào {w['calls_sale']}"),  # «em好» bị dịch thành «Em ổn chứ?»
                 ("我们", "chúng tôi"), ("咱们", "chúng tôi"), ("您们", f"bên {w['calls_sale']}"), ("你们", f"bên {w['calls_sale']}"),
                 ("您", w["calls_sale"]), ("你", w["calls_sale"]), ("我", w["customer_self"])]
    for zh, vi in pairs:
        text = text.replace(zh, vi)
    return text


# --------------------------------------------------------------------------- #
# Dựng lại prompt từ mẫu
# --------------------------------------------------------------------------- #

def fill(template: str, slots: dict[str, str]) -> str:
    return re.sub(r"\{(N|DIFF|BUY|PERSONA|PERSON|ID|PRODUCT)\}", lambda m: slots[m[1]], template)


def english_slots(r: dict) -> dict[str, str]:
    return {"N": str(r["soft_user_made_decision_turn"]), "DIFF": r["difficulty"], "BUY": str(r["buy_propensity"]),
            "PERSONA": r["user_persona"], "PERSON": r["scenario"].get("person_info") or "", "ID": r["id"],
            "PRODUCT": r["product"]["product_info"]}


# --------------------------------------------------------------------------- #
# Lệnh gọi model
# --------------------------------------------------------------------------- #

def glossary_text() -> str:
    lines = []
    for domain, entries in GLOSSARY.items():
        if domain.startswith("_") or domain in ("personas", "difficulty_vi"):
            continue
        lines.append(f"[{domain}]")
        lines += [f"{zh} = {vi}" for zh, vi in entries.items()]
    return "\n".join(lines)


SYSTEM = """You are a professional Chinese→Vietnamese translator specialising in finance (banking, insurance, funds, securities) and e-commerce sales. You translate sales-training dialogues for Vietnamese sales staff, so the result must read like natural spoken Vietnamese used in Vietnam, while staying 100% faithful to the source.

FIDELITY (most important)
1. Translate meaning exactly: never add, drop, soften or embellish facts, conditions, qualifiers or hedges. Keep every number, percentage, date, code, ID, product name and brand exactly as in the source (digits unchanged; Vietnamese thousands separator '.' and decimal ',' are fine, e.g. 500,000 → 500.000, 2.5% → 2,5%).
2. Amounts: never convert currency. 元/块/块钱/RMB → "tệ" (first mention "nhân dân tệ"). Expand 万/亿 into full numbers: 50万元 → 500.000 tệ; 2亿元 → 200 triệu tệ; 1.5万 → 15.000.
3. Use the SAME Vietnamese/Latin rendering of a product name everywhere in the record (product_info and messages). If product_info gives an English product name, keep that English name as-is in messages and product_info. Translate descriptive product names into Vietnamese; keep real brands in Latin form (Huawei, Apple, Alipay, WeChat, Taobao).
4. If product_info is a JSON string, return a valid JSON string with the same keys; translate only the values. If it is plain text, keep its line structure and labels (translate the labels).
5. Chinese idioms/sales slang: translate by meaning, not word for word.
6. TRANSLATE, DO NOT SUMMARISE. Go sentence by sentence and clause by clause. Never condense, merge, reorder or skip any clause, topic phrase ("关于X…"), qualifier ("全额", "明确", "当场", "立案"), example, or repeated mention — a number or term mentioned twice in the source must appear twice in the translation. Every piece of information in a Chinese message must survive. The Vietnamese is normally 1.5-3x longer than the Chinese in characters; a much shorter result means something was dropped.
7. Never replace a specific term with a different, more familiar one (e.g. 凭证 = chứng từ, NOT hóa đơn; 立案 = lập hồ sơ vụ án/thụ lý). If the right Vietnamese term is uncertain, translate literally and add the term to "flags".

TERMINOLOGY: follow the glossary below; for terms not listed use the standard term used by Vietnamese banks, insurers and securities firms. Chinese-only institutions or schemes: keep the original name in pinyin/English and add a short Vietnamese gloss at first mention.

REGISTER
- Dialogue is SPOKEN conversation: natural, concise, idiomatic Vietnamese; use particles (ạ, nhé, nha, nhỉ, à, thế) where the source uses 呢/吧/啊/哈/呀/~. Never produce written-document or machine-translated phrasing. The salesperson is polite and warm; the customer sounds like a real person.
- Pronouns: follow the ADDRESS RULE given in the user message and apply it to EVERY message consistently ('您' → the customer's title for the salesperson's turns; '我' → self-reference per role). Never mix 'bạn/anh/chị' within one record.
- Keep emoji, '~', '!' and punctuation style; do not add stage directions or brackets.
- Profile fields are third-person descriptions of the customer: write neutral descriptive Vietnamese.

Return only the JSON object."""


TASK_HEAD = """THIS CALL: the record header. You receive ONE JSON object and return ONE JSON object.
INPUT: {"customer": {"age_group","gender","occupation","location"}, "customer_profile": {...}, "product_info": str, "alignment_reason": str|null}
OUTPUT (JSON only): {"occupation": str, "location": str, "motivations": str, "pain_points": str, "decision_factors": str, "communication_preferences": str, "product_info": str, "alignment_reason": str|null, "naming": [{"source": str, "vi": str}], "flags": [str]}
- "naming": the FINAL Vietnamese rendering of the product name(s) and of key Chinese-only terms/institutions in this record. It is reused for the whole dialogue, so settle the wording now.
- "flags": short English notes for anything you were unsure about (ambiguous term, garbled source). Empty list if none."""

TASK_WINDOW = """THIS CALL: a window of consecutive dialogue messages. You receive ONE JSON object and return ONE JSON object.
INPUT: {"naming": [{"source","vi"}], "context": [{"n","role","zh","vi"}], "messages": {"<n>": "<Chinese text>", ...}}
- "context" = the previous messages, already translated (read-only, for continuity of names, terms and pronouns).
OUTPUT (JSON only): {"messages": {"<n>": "<Vietnamese text>", ...}, "flags": [str]}
- Return EXACTLY the same keys as the input "messages". The text under key n must translate ONLY the source text under key n: never move, merge or split content across keys, never skip a key.
- Use the "naming" renderings verbatim."""


def system_prompt(task: str = "") -> str:
    return SYSTEM + "\n\nGLOSSARY (zh = vi)\n" + glossary_text() + ("\n\n" + task if task else "")


def make_payload(r: dict, sections: dict[str, str] | None) -> dict[str, Any]:
    info = basic_info(sections) if sections else {}
    return {
        "customer": {k: info.get(k) for k in ("age_group", "gender", "occupation", "location")},
        "customer_profile": {f: sections[f] for f in PROFILE_FIELDS} if sections else {},
        "product_info": r["product"]["product_info"] or "",
        "alignment_reason": r.get("alignment_reason"),
    }


class QuotaExhaustedError(RuntimeError):
    """Khóa API hết tiền/hạn mức: thử lại hay đổi thứ tự đều vô ích, phải dừng cả lô để người dùng nạp thêm."""


def fatal_api_error(exc: Exception) -> QuotaExhaustedError | None:
    text = str(exc)
    if "insufficient_quota" in text or "credit_balance_exhausted" in text:
        return QuotaExhaustedError("Tài khoản OpenAI hết hạn mức (insufficient_quota) — nạp thêm tại "
                              "https://platform.openai.com/settings/organization/billing rồi chạy lại cùng lệnh để tiếp tục")
    return None


class Meter:
    """Cộng dồn token và độ trễ của mọi lệnh gọi (an toàn khi nhiều luồng)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.data: dict[str, Counter] = {}

    def add(self, key: str, usage, seconds: float) -> None:
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        with self.lock:
            c = self.data.setdefault(key, Counter())
            c["calls"] += 1
            c["prompt"] += usage.prompt_tokens
            c["cached"] += cached
            c["completion"] += usage.completion_tokens
            c["ms"] += int(seconds * 1000)


def call_json(client, model: str, system: str, user: str, meter: Meter | None = None, key: str = "") -> dict:
    kw: dict[str, Any] = {"model": model, "response_format": {"type": "json_object"},
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if LLM_BASE_URL:  # mô hình mở trong vLLM: tắt chế độ suy nghĩ của Qwen3 (dịch không cần), lấy mẫu gần xác định
        kw.update(temperature=0.2, top_p=0.9, seed=20261008,
                  extra_body={"chat_template_kwargs": {"enable_thinking": False}, "repetition_penalty": 1.03})
    elif model.startswith("gpt-5") or model[:2] in ("o1", "o3", "o4"):  # model suy nghĩ: tắt suy nghĩ cho việc dịch
        kw["reasoning_effort"] = "none"
    else:
        kw.update(temperature=0.2, seed=20261008)
    t0 = time.perf_counter()
    res = client.chat.completions.create(**kw)
    if meter is not None:
        meter.add(key or model, res.usage, time.perf_counter() - t0)
    choice = res.choices[0]
    if choice.finish_reason != "stop":
        raise ValueError(f"finish_reason={choice.finish_reason}")
    return json.loads(choice.message.content)


def translate_long(client, model: str, text: str, meter: Meter) -> str:
    """product_info quá dài: cắt ở ranh giới dòng ≤ CHUNK_CHARS, dịch từng đoạn thành văn bản thuần."""
    chunks, current = [], ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > CHUNK_CHARS:
            chunks.append(current)
            current = ""
        current += ("\n" if current else "") + line
    if current:
        chunks.append(current)
    out = []
    for chunk in chunks:
        res = call_json(client, model, system_prompt() + '\n\nTHIS CALL: input {"text": str} → output {"text": str}, '
                        "translate the text only; keep line structure.", json.dumps({"text": chunk}, ensure_ascii=False),
                        meter, f"{model}:long")
        out.append(res["text"])
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Kiểm tra tự động
# --------------------------------------------------------------------------- #

NUMBER = re.compile(r"\d[\d.,]*\d|\d")
# Số còn đơn vị Trung Quốc (50万) = nguồn chưa khai triển (đường GPT) → bản dịch viết «500.000», không so được con số.
# Chỉ xét chữ số đứng trước đơn vị: «万一», «千万别» không phải con số, không được làm tắt kiểm tra của cả tin.
BIG_UNITS = re.compile(r"\d\s*[万亿千]")


def numbers(text: str) -> Counter:
    return Counter(re.sub(r"[.,\s]", "", m) for m in NUMBER.findall(text))


# Số tiền viết bằng đồng Việt Nam. Chỉ bắt sau số/từ chỉ lượng để không nhầm «hợp đồng», «đồng ý», «cộng đồng».
VND = re.compile(r"(?:\d[\d.,]*|chục|trăm|nghìn|ngàn|triệu|tỷ)\s*(?:nghìn|ngàn|triệu|tỷ)?\s*(?:đồng|VND|VNĐ)\b|\bVN[DĐ]\b", re.I)


DOLLAR = re.compile(r"đô[- ]la|\bUSD\b|\$", re.I)
# «1个老师» → «mỗi giáo viên», «0刺激» → «không gây kích ứng»: dịch đúng nhưng không còn chữ số
DIGIT_WORDS = {"0": ("không",), "1": ("một", "mỗi", "từng"), "2": ("hai", "đôi"), "3": ("ba",), "4": ("bốn", "tư"),
               "5": ("năm",), "6": ("sáu",), "7": ("bảy",), "8": ("tám",), "9": ("chín",), "10": ("mười",)}


def missing_numbers(src: str, vi: str) -> list[str]:
    """Con số của nguồn không còn trong bản dịch. Chấp nhận số viết bằng chữ và «N折» đã quy đổi (9折 → giảm 10%)."""
    def discount(n: str) -> str | None:
        if not re.search(rf"{n[0]}\.?{n[1:]}\s*折" if len(n) > 1 else rf"(?<![\d.]){n}\s*折", src):
            return None
        return str(100 - int(n) * 10) if len(n) == 1 else str(100 - int(n))

    return sorted(n for n in numbers(src) - numbers(vi)
                  if not any(re.search(rf"\b{word}\b", vi, re.I) for word in DIGIT_WORDS.get(n, ()))
                  and not ((off := discount(n)) and re.search(rf"\b{off}\s*%", vi)))


def _check_pairs(pairs: list[tuple[str, str, Any]]) -> list[str]:
    errors = []
    for where, src, vi in pairs:
        if not isinstance(vi, str) or not vi.strip():
            errors.append(f"{where}: empty")
            continue
        if HAN.search(vi):
            errors.append(f"{where}: Chinese characters left: {''.join(HAN.findall(vi))[:12]}")
        if not BIG_UNITS.search(src):
            missing = missing_numbers(src, vi)
            if missing:
                errors.append(f"{where}: numbers missing from translation: {sorted(missing)}")
        if DOLLAR.search(vi) and not DOLLAR_SRC.search(src):
            errors.append(f"{where}: currency converted to dollars: {DOLLAR.search(vi).group(0)}")
        if "越南" not in src and VND.search(vi):
            errors.append(f"{where}: currency converted to Vietnamese đồng: {VND.search(vi).group(0)}")
        if where.startswith("message") and len(src) > 8 and not (1.0 <= len(vi) / len(src) <= 7.0):
            errors.append(f"{where}: suspicious length ratio {len(vi) / len(src):.1f}")
    return errors


def check_head(payload: dict, out: dict) -> list[str]:
    pairs = [("product_info", payload["product_info"], out.get("product_info") or "")]
    for field in PROFILE_FIELDS:
        if payload["customer_profile"].get(field):
            pairs.append((field, payload["customer_profile"][field], out.get(field) or ""))
    return _check_pairs(pairs)


# Câu mở đầu «Em vừa/muốn/thấy…» trong lời KHÁCH = khách tự xưng «em»; «em» luôn là cách khách gọi nhân viên bán hàng.
# Chỉ bắt những động từ chỉ có thể nói về bản thân (không có «xem/cần/có/không…» vì «Em xem lại giúp anh» là câu cầu khiến).
CUSTOMER_SELF_EM = re.compile(r"(?:^|[.!?…\n]\s*)(?:Dạ,?\s+)?(?:Gần đây,?\s+)?[Ee]m\s+(?:đang\s+|cũng\s+|rất\s+)?"
                              r"(?:vừa|muốn|thấy|sợ|thích|đọc|lo lắng|quan tâm|nghe nói)\b")


def check_window(src: dict[str, str], out: Any, roles: dict[str, str] | None = None) -> list[str]:
    got = out.get("messages") if isinstance(out, dict) else None
    if not isinstance(got, dict):
        return ["messages: expected an object keyed by message number"]
    errors = []
    if set(got) != set(src):
        errors.append(f"messages: keys must be exactly {sorted(src, key=int)}; missing {sorted(set(src) - set(got), key=int)}, "
                      f"extra {sorted(set(got) - set(src))}")
    errors += _check_pairs([(f"message {k}", src[k], got.get(k)) for k in sorted(src, key=int) if k in got])
    for k, role in (roles or {}).items():
        if role == "user" and isinstance(got.get(k), str) and CUSTOMER_SELF_EM.search(got[k]):
            errors.append(f"message {k}: the customer refers to self as 'em' — 'em' is how the customer addresses the salesperson; "
                          "follow the ADDRESS RULE (customer self = 'tôi'/'mình' or the elder title)")
    return errors


# --------------------------------------------------------------------------- #
# Dịch một bản ghi
# --------------------------------------------------------------------------- #

WINDOW = 8   # số lượt dịch trong một lệnh gọi: đủ ngắn để model không mất căn chỉnh giữa các lượt
CONTEXT = 4  # số lượt đã dịch gần nhất cho model xem lại


def _attempt(client, model, system, user, errors, meter, verify):
    """Gọi tối đa 2 lần; lần 2 kèm danh sách lỗi của lần 1. Trả (kết quả, lỗi còn lại, số lần gọi)."""
    out: Any = {}
    for attempt in (1, 2):
        prompt = user if not errors else (
            user + "\n\nA previous answer was rejected for these problems — fix them and return the full JSON again:\n- "
            + "\n- ".join(errors[:10]))
        try:
            out = call_json(client, model, system, prompt, meter, model)
        except Exception as exc:  # noqa: BLE001 — mạng/timeout/JSON hỏng: thử lại một lần
            if (fatal := fatal_api_error(exc)) is not None:
                raise fatal from exc
            errors = [f"invalid response: {type(exc).__name__}: {str(exc)[:80]}"]
            continue
        errors = verify(out)
        if not errors:
            return out, [], attempt
    return out, errors, 2


def translate_record(client, model: str, r: dict, meter: Meter, feedback: list[str] | None = None) -> dict:
    sections = parse_person(r["scenario"].get("person_info"))
    payload = make_payload(r, sections)
    long_product = len(payload["product_info"]) > LONG_PRODUCT_CHARS
    long_text = payload["product_info"] if long_product else None
    if long_product:
        payload["product_info"] = "(translated separately)"
    info = payload["customer"]
    rule = f"ADDRESS RULE: {address_rule(info.get('age_group'), info.get('gender'))}"
    notes = list(feedback or [])

    def about(number: int | None) -> list[str]:
        return [n for n in notes if (re.search(r"message (\d+)", n) and int(re.search(r"message (\d+)", n).group(1)) == number)
                or (number is None and not re.search(r"message \d+", n))]

    # 1) phần đầu: hồ sơ khách + sản phẩm + bảng tên gọi cố định
    head, head_errors, attempts = _attempt(
        client, model, system_prompt(TASK_HEAD), f"{rule}\n\nINPUT:\n" + json.dumps(payload, ensure_ascii=False),
        about(None), meter, lambda o: check_head(payload, o))
    naming = head.get("naming") if isinstance(head.get("naming"), list) else []
    flags = list(head.get("flags") or [])
    errors = list(head_errors)

    # 2) lời thoại theo cửa sổ, tuần tự để có bản dịch các lượt trước làm ngữ cảnh
    msgs = r["messages"]
    vi: dict[int, str] = {}
    for start in range(0, len(msgs), WINDOW):
        numbers_in_window = list(range(start + 1, min(start + WINDOW, len(msgs)) + 1))
        src = {str(n): msgs[n - 1]["content"] for n in numbers_in_window}
        context = [{"n": n, "role": msgs[n - 1]["role"], "zh": msgs[n - 1]["content"][:120], "vi": vi[n]}
                   for n in range(max(1, start + 1 - CONTEXT), start + 1) if n in vi]
        user = (f"{rule}\n\nINPUT:\n" + json.dumps({"naming": naming, "context": context, "messages": src}, ensure_ascii=False))
        window_notes = [x for n in numbers_in_window for x in about(n)]
        out, left, used = _attempt(client, model, system_prompt(TASK_WINDOW), user, window_notes, meter,
                                   lambda o, src=src, roles={str(n): msgs[n - 1]["role"] for n in numbers_in_window}:
                                   check_window(src, o, roles))
        attempts = max(attempts, used)
        got = out.get("messages") if isinstance(out, dict) and isinstance(out.get("messages"), dict) else {}
        for n in numbers_in_window:
            vi[n] = got.get(str(n)) if isinstance(got.get(str(n)), str) else ""
        flags += list(out.get("flags") or []) if isinstance(out, dict) else []
        errors += left

    result_out = dict(head)
    result_out.pop("naming", None)
    result_out["messages"] = [vi[n] for n in range(1, len(msgs) + 1)]
    result_out["flags"] = flags
    if long_product and not errors:
        result_out["product_info"] = translate_long(client, model, long_text, meter)
        if HAN.search(result_out["product_info"]):
            errors.append("product_info(chunked): Chinese characters left")
    return {"out": result_out, "errors": errors, "attempts": attempts, "sections": sections, "long_product": long_product,
            "naming": naming}


# --------------------------------------------------------------------------- #
# Dịch bằng mô hình dịch máy thuần (Hunyuan-MT): không nhận chỉ thị nên kiểm soát ở NGUỒN và kiểm tra ở ĐẦU RA
# --------------------------------------------------------------------------- #

ZH_PROMPT = "把下面的文本翻译成越南语，不要额外解释。\n\n"
EN_PROMPT = "Translate the following segment into Vietnamese, without additional explanation.\n\n"
PIN_DOMAINS = ("banking", "insurance", "investment", "ecommerce", "platforms_and_brands", "places", "institutions")
# 定期 là «có kỳ hạn» trong ngân hàng nhưng «định kỳ» trong hàng hóa (定期检查) → chỉ ghim thuật ngữ đúng danh mục
COMMON_DOMAINS = ("platforms_and_brands", "places", "institutions")
# Thuật ngữ ngân hàng chỉ ghim cho tiền gửi: ở bảo hiểm/đầu tư, 定期 là «định kỳ» (定期体检, 定期发报告)
CATEGORY_DOMAINS = {"bank_deposits": ("banking", "investment"), "fund_investment": ("investment",), "stocks": ("investment",),
                    "insurance": ("insurance",), "products": ("ecommerce",)}
# Dịch sai là NGƯỢC nghĩa (活期 → «có kỳ hạn»): bản dịch phải chứa đúng cụm này, không thì dịch lại
MUST_KEEP = {"活期": ("không kỳ hạn", r"không (?:có )?kỳ hạn"), "定期": ("có kỳ hạn", r"(?<!không )(?<!không có )kỳ hạn")}
UNIT = re.compile(r"(\d+(?:\.\d+)?)\s*([万亿千])")
FACTOR = {"十": 10, "百": 100, "千": 1_000, "万": 10_000, "亿": 100_000_000}
LOWER_PART = re.compile(r"(\d+(?:\.\d+)?)\s*([千百万])")
# «3万2» = 32.000 (khẩu ngữ): MỘT chữ số đứng sau 万/千 mà không phải số lượng riêng như «5年», «2个», «3%»
CN_DIGIT = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_AMOUNT = re.compile(r"(?<![零一二两三四五六七八九十百千万亿几])[一二两三四五六七八九十][零一二两三四五六七八九十百千万亿]*")


def cn_number(run: str) -> int | None:
    """Giá trị của dãy số Hán có 千/万/亿; None nếu là khoảng ước lượng («一两千», «三五万») hoặc không có đơn vị lớn."""
    if not re.search(r"[千万亿]", run) or re.search(r"[一二两三四五六七八九]{2}", run):
        return None
    total = section = digit = 0
    last_unit = 1
    for ch in run:
        if ch in CN_DIGIT:
            digit = CN_DIGIT[ch]
        elif ch in "十百千":
            unit = FACTOR.get(ch, 10)
            section += (digit or (1 if ch == "十" else 0)) * unit
            digit, last_unit = 0, unit
        else:  # 万 / 亿
            total += (section + digit) * FACTOR[ch]
            section = digit = 0
            last_unit = FACTOR[ch]
    if digit and last_unit >= 1_000:  # khẩu ngữ: 一万二 = 12.000, 三千五 = 3.500
        return total + section + digit * last_unit // 10
    return total + section + digit


COLLOQUIAL_TAIL = re.compile(r"(\d)(?![\d.,%年个岁次期月天号周人家款件元块倍])")
CURRENCY = re.compile(r"\b(?:CNY|RMB|NDT|Yuan|yuan)\b")
DONG_AMOUNT = re.compile(r"(\d[\d.,]*\d|\d)\s*(?:đồng|VND|VNĐ)\b", re.I)
DOLLAR_AMOUNT = re.compile(r"(\d[\d.,]*\d|\d)\s*(?:đô[- ]la|USD)\b", re.I)
DOLLAR_SRC = re.compile(r"美元|美金|美刀|刀|USD|\$|dollar", re.I)
MAGNITUDE = {"chục": "十", "trăm": "百", "nghìn": "千", "ngàn": "千", "triệu": "百万", "tỷ": "亿"}
DONG_WORD = re.compile(r"(?<!chục )(?<!trăm )(?<!nghìn )(?<!ngàn )\b(chục|trăm|nghìn|ngàn|triệu|tỷ)\s+(?:đồng|VND|VNĐ)\b", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?。！？])\s+")
MT_ATTEMPTS = ((0.3, 1.0), (0.7, 1.05), (0.9, 1.1))  # (nhiệt độ, repetition_penalty): thử lại thì tăng độ ngẫu nhiên


def expand_units(text: str) -> str:
    """50万 → 500,000 · 10万4千 → 104,000 · 3万2 → 32,000 · 50万20年 → 500,000 20年 (không dính thành 500,00020).

    Số viết bằng chữ Hán có 千/万/亿 cũng đổi ra chữ số (十万 → 100,000), để bước kiểm tra số liệu và bước sửa nhãn tiền
    đối chiếu được. Để mô hình dịch máy không phải tự đổi đơn vị Trung Quốc — nó đổi sai khá thường xuyên.
    """
    text = CN_AMOUNT.sub(lambda m: f"{v:,}" if (v := cn_number(m.group(0))) is not None else m.group(0), text)
    out, pos = [], 0
    for m in UNIT.finditer(text):
        if m.start() < pos:  # đã gộp vào số ghép đứng trước
            continue
        value, end = float(m[1]) * FACTOR[m[2]], m.end()
        lower = LOWER_PART.match(text, end)
        tail = COLLOQUIAL_TAIL.match(text, end)
        if lower and FACTOR[lower[2]] < FACTOR[m[2]]:
            value, end = value + float(lower[1]) * FACTOR[lower[2]], lower.end()
        elif tail and m[2] != "亿":
            value, end = value + int(tail[1]) * FACTOR[m[2]] // 10, tail.end()
        out += [text[pos:m.start()], f"{round(value):,}", " " if text[end:end + 1].isdigit() else ""]
        pos = end
    return "".join(out) + text[pos:]


def _short(vi: str) -> str:
    """Cách gọi ngắn gọn để ghim: bỏ phần chú thích trong ngoặc, lấy phương án đầu tiên khi có «a/b»."""
    return re.split(r"\s+[—(]", vi)[0].split("/")[0].strip()


def glossary_pins(category: str | None = None) -> list[tuple[str, str]]:
    domains = COMMON_DOMAINS + CATEGORY_DOMAINS[category] if category in CATEGORY_DOMAINS else PIN_DOMAINS
    pins = {zh: _short(vi) for domain in domains for zh, vi in GLOSSARY[domain].items() if len(zh) >= 2 and "=" not in vi}
    return sorted(pins.items(), key=lambda kv: -len(kv[0]))  # cụm dài thay trước: 存款保险 trước 保险


def pin_glossary(text: str, category: str | None = None) -> str:
    """Thay thuật ngữ tiếng Trung bằng tiếng Việt đã chốt TRƯỚC khi dịch: mô hình giữ nguyên từ Latin trong câu nguồn."""
    for zh, vi in glossary_pins(category):
        text = text.replace(zh, f" {vi} ")  # chừa khoảng trắng: «lãi suất2.5%» dễ bị đọc dính, «lãi suất 2.5%» thì không
    return re.sub(r"[ 	]{2,}", " ", text).strip(" 	")


# 块 đứng một mình sau chữ số Hán nhỏ (一块/两块) có thể là lượng từ «miếng/cục», nên chỉ đổi sau chữ số Ả Rập, 十/百/千/万.
MONEY = re.compile(r"(?<=[\d十百千万])\s*块(?!钱)|(?<=[\d十百千万几两一二三四五六七八九零])\s*(?:块钱|元(?![素旦宵]))")


JIN = re.compile(r"(\d+(?:\.\d+)?)\s*(?<!公)斤")


def pin_jin(text: str) -> str:
    """150斤 → 150 cân (斤 = 0,5 kg): không ghim thì mô hình viết «150 kg», gấp đôi giá trị thật. 公斤 vẫn là kg."""
    return JIN.sub(r"\1 cân", text)


def pin_money(text: str) -> str:
    """129块 → 129 tệ, 几十块 → 几十 tệ, 百元 → 百 tệ: không ghim thì mô hình đổi sang «đồng» và sai giá trị (129 tệ ≠ 129 đồng).

    美元/港元/日元… không bị đổi vì đứng trước 元 là chữ Hán chứ không phải chữ số.
    """
    return MONEY.sub(" tệ", text.replace("人民币", " nhân dân tệ "))


# 豁免 (miễn đóng phí khi mắc bệnh/tử vong) hay bị dịch thành «miễn phí» = cho không, ngược nghĩa quyền lợi bảo hiểm.
# Chỉ sửa khi nguồn có 豁免 và KHÔNG có 免费 (miễn phí thật). Thứ tự quan trọng: cụm dài trước.
TERM_FIXES = [("豁免", "免费", [(r"\bmiễn phí đóng\b", "miễn đóng"), (r"\bmiễn phí bảo hiểm\b", "miễn đóng phí bảo hiểm"),
                              (r"\bmiễn phí\b(?! đóng)", "miễn đóng phí")])]


def normalize_terms(text: str, zh: str) -> str:
    for trigger, exclude, fixes in TERM_FIXES:
        if trigger in zh and exclude not in zh:
            for pattern, repl in fixes:
                text = re.sub(pattern, lambda m, r=repl: r[:1].upper() + r[1:] if m.group(0)[:1].isupper() else r, text, flags=re.I)
    return text


def normalize_currency(text: str, src: str = "") -> str:
    """CNY/RMB/yuan → tệ; «129 đồng» → «129 tệ» khi 129 có trong câu nguồn (mô hình chỉ đổi nhãn, con số vẫn đúng).

    Số tiền đã bị quy đổi giá trị («vài chục nghìn đồng» cho 几十块) không sửa được bằng quy tắc → để bước kiểm tra bắt.
    """
    known = numbers(src)
    text = DONG_AMOUNT.sub(lambda m: f"{m[1]} tệ" if re.sub(r"[.,]", "", m[1]) in known else m.group(0), text)
    if not DOLLAR_SRC.search(src):
        text = DOLLAR_AMOUNT.sub(lambda m: f"{m[1]} tệ" if re.sub(r"[.,]", "", m[1]) in known else m.group(0), text)
    # «hàng nghìn đồng» cho 好几千: một từ chỉ lượng khớp chữ Hán trong nguồn → chỉ sai nhãn. «chục nghìn đồng» cho 几十块
    # (hai từ chỉ lượng = đã quy đổi giá trị) thì không sửa, để kiểm tra bắt.
    text = DONG_WORD.sub(lambda m: f"{m[1]} tệ" if MAGNITUDE[m[1].lower()] in src else m.group(0), text)
    return CURRENCY.sub("tệ", text)


def normalize_pronouns(text: str, role: str, w: dict[str, str]) -> str:
    """Sửa đại từ ở ĐẦU RA tiếng Việt: câu nguồn ẩn chủ ngữ (không có 我/您) thì mô hình tự chọn «tôi/bạn/quý khách».

    Tập đại từ nhỏ và đóng nên đổi bằng quy tắc là đủ tin cậy; giữ chữ hoa đầu câu; «bạn bè» không bị đổi.
    """
    def sub(pattern: str, repl: str) -> None:
        nonlocal text
        text = re.sub(pattern, lambda m: repl[:1].upper() + repl[1:] if m.group(0)[:1].isupper() else repl, text)

    if role == "assistant":  # sale nói với khách
        sub(r"\b(?:[Qq]uý khách|[Qq]uý vị|[Cc]ác bạn|[Bb]ạn)\b(?!\s+bè)", w["title"])
        sub(r"\b[Cc]húng tôi\b", f"bên {w['sale_self']}")
        sub(r"\b[Tt]ôi\b", w["sale_self"])
    else:  # khách nói với sale
        sub(r"\b[Cc]ác bạn\b", f"bên {w['calls_sale']}")
        sub(r"\b(?:[Qq]uý khách|[Bb]ạn)\b(?!\s+bè)", w["calls_sale"])
        if w["customer_self"] != "tôi":
            sub(r"(?<!chúng )(?<!Chúng )\b[Tt]ôi\b", w["customer_self"])
    return text


def mt_call(client, model: str, text: str, meter: Meter, temperature: float = 0.3, penalty: float = 1.0) -> str:
    if not HAN.search(text) and not re.search(r"[A-Za-z]{3,}", text):
        return text  # số, mã, ký hiệu: không cần dịch
    t0 = time.perf_counter()
    res = client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": (ZH_PROMPT if HAN.search(text) else EN_PROMPT) + text}],
        temperature=temperature, top_p=0.6, max_tokens=2048, seed=20261008, extra_body={"top_k": 20, "repetition_penalty": penalty})
    meter.add(model, res.usage, time.perf_counter() - t0)
    if res.choices[0].finish_reason != "stop":
        raise ValueError(f"finish_reason={res.choices[0].finish_reason}")
    return res.choices[0].message.content.strip()


def mt_text(client, model: str, text: str, meter: Meter, pin: bool = True, category: str | None = None
            ) -> tuple[str, list[str], int]:
    """Dịch một đoạn (hồ sơ, sản phẩm…): theo dòng, đoạn dài chia theo câu; kiểm tra số liệu/chữ Hán, lỗi thì thử lại."""
    if not text.strip():
        return text, [], 1
    pieces: list[str] = []
    for line in text.split("\n"):
        if len(line) <= 900:
            pieces.append(line)
        else:
            chunk = ""
            for sentence in SENTENCE_END.split(line):
                if chunk and len(chunk) + len(sentence) > 900:
                    pieces.append(chunk)
                    chunk = ""
                chunk += (" " if chunk else "") + sentence
            pieces.append(chunk)
    out, errors, used = [], [], 1
    for piece in pieces:
        if not piece.strip():
            out.append(piece)
            continue
        source = expand_units(piece)
        done, left = "", ["untranslated"]
        for used_i, (temp, penalty) in enumerate(MT_ATTEMPTS, 1):
            try:
                done = normalize_currency(mt_call(client, model, pin_glossary(pin_jin(pin_money(source)), category) if pin else source,
                                                  meter, temp, penalty), source + "\n" + piece)
            except Exception as exc:  # noqa: BLE001
                if (fatal := fatal_api_error(exc)) is not None:
                    raise fatal from exc
                left = [f"invalid response: {type(exc).__name__}: {str(exc)[:80]}"]
                continue
            left = _check_pairs([("text", source, done)])
            used = max(used, used_i)
            if not left:
                break
        out.append(done)
        errors += left
    return "\n".join(out), errors, used


ZH_SENTENCE = re.compile(r"(?<=[。！？!?；;])")


def _mt_unit(client, model: str, label: str, role: str, zh: str, words: dict[str, str], meter: Meter, category: str | None,
             must: dict[str, tuple[str, str]]) -> tuple[str, list[str], int]:
    """Dịch một tin (hoặc một câu) với tối đa 3 lần thử; trả bản ít lỗi nhất."""
    expanded = expand_units(zh)
    source = pin_glossary(pin_jin(pin_money(pin_pronouns(expanded, role, words))), category)
    best: tuple[str, list[str]] | None = None
    for used, (temp, penalty) in enumerate(MT_ATTEMPTS, 1):
        try:
            raw = mt_call(client, model, source, meter, temp, penalty)
            out = normalize_pronouns(normalize_terms(normalize_currency(raw, expanded + "\n" + zh), zh), role, words)
        except Exception as exc:  # noqa: BLE001
            if (fatal := fatal_api_error(exc)) is not None:
                raise fatal from exc
            best = best or ("", [f"{label}: invalid response: {type(exc).__name__}: {str(exc)[:80]}"])
            continue
        errors = check_message(label, role, expanded, out, {t: v for t, v in must.items() if t in zh}, words)
        if not errors:
            return out, [], used
        if best is None or not best[0] or len(errors) < len(best[1]):
            best = (out, errors)
    return best[0], best[1], len(MT_ATTEMPTS)


THIRD_PARTY_ZH = re.compile(r"[他她]|商家|卖家|店家|客服|厂家|平台|博主|朋友|家人")


def check_message(label: str, role: str, expanded: str, out: str, must: dict[str, tuple[str, str]],
                  words: dict[str, str] | None = None) -> list[str]:
    errors = _check_pairs([(label, expanded, out)])
    if role == "user" and CUSTOMER_SELF_EM.search(out):
        errors.append(f"{label}: the customer refers to self as 'em'")
    # Câu nguồn nói thẳng với người kia (你/您) mà bản dịch lại nói về «họ/người bán/anh ấy»: thường gặp ở tin chốt cuối
    if words and re.search(r"[你您]", expanded) and not THIRD_PARTY_ZH.search(expanded):
        third = (re.search(rf"\b{words['title']} ấy\b", out, re.I) if role == "assistant"
                 else re.search(r"\b(?:bên họ|phía họ|người bán)\b", out, re.I))
        if third:
            errors.append(f"{label}: addresses the other party in the third person: {third.group(0)}")
    for weight in JIN.findall(expanded):
        if re.search(rf"\b{re.escape(weight)}\s*(?:kg|ki-lô)", out, re.I):
            errors.append(f"{label}: {weight}斤 (= 0,5 kg) translated as {weight} kg")
    return errors + [f"{label}: {term} must be translated as '{vi}'" for term, (vi, ok) in must.items() if not re.search(ok, out, re.I)]


def mt_message(client, model: str, n: int, role: str, zh: str, words: dict[str, str], meter: Meter,
               category: str | None = None) -> tuple[str, list[str], int]:
    """Dịch cả tin; nếu 3 lần đều lỗi thì dịch lại TỪNG CÂU (câu ngắn ít bị bỏ ý/Việt hóa) và giữ bản ít lỗi hơn."""
    must = {t: v for t, v in MUST_KEEP.items() if t in zh and "banking" in CATEGORY_DOMAINS.get(category, ())}
    label = f"message {n}"
    out, errors, used = _mt_unit(client, model, label, role, zh, words, meter, category, must)
    lines = zh.split("\n")
    if not errors or sum(len([x for x in ZH_SENTENCE.split(line) if x.strip()]) for line in lines) < 2:
        return out, errors, used
    done_lines = []
    for line in lines:
        parts = [x for x in ZH_SENTENCE.split(line) if x.strip()]
        done_lines.append(" ".join(_mt_unit(client, model, label, role, part, words, meter, category, must)[0] for part in parts))
    joined = "\n".join(done_lines)
    joined_errors = check_message(label, role, expand_units(zh), joined, must, words)
    if len(joined_errors) < len(errors):
        return joined, joined_errors, used + 1
    return out, errors, used


def translate_record_mt(client, model: str, r: dict, meter: Meter, feedback: list[str] | None = None) -> dict:
    """Cùng hợp đồng đầu ra với translate_record. `feedback` bị bỏ qua: mô hình dịch máy không đọc được lời nhắc sửa lỗi."""
    from concurrent.futures import ThreadPoolExecutor

    sections = parse_person(r["scenario"].get("person_info"))
    payload = make_payload(r, sections)
    info = payload["customer"]
    words = address_words(info.get("age_group"), info.get("gender"))
    cat = r.get("category")
    tasks: dict[Any, Any] = {}
    with ThreadPoolExecutor(8) as pool:
        for n, m in enumerate(r["messages"], 1):
            tasks[("msg", n)] = pool.submit(mt_message, client, model, n, m["role"], m["content"], words, meter, cat)
        for field, text in payload["customer_profile"].items():
            tasks[("profile", field)] = pool.submit(mt_text, client, model, text, meter, True, cat)
        for key in ("occupation", "location"):
            value = str(info.get(key) or "")
            known = GLOSSARY["occupations"].get(value) or GLOSSARY["places"].get(value)
            tasks[(key,)] = pool.submit(lambda v=value, k=known: (k, [], 1) if k else mt_text(client, model, v, meter, pin=False))
        if payload["alignment_reason"]:
            tasks[("alignment",)] = pool.submit(mt_text, client, model, payload["alignment_reason"], meter, True, cat)
        raw_product = payload["product_info"]
        product_json = None
        if raw_product.lstrip().startswith("{"):
            try:
                product_json = json.loads(raw_product)
            except ValueError:
                product_json = None
        if isinstance(product_json, dict):
            for k, v in product_json.items():
                tasks[("product", k)] = pool.submit(mt_text, client, model, v, meter, True, cat) if isinstance(v, str) else None
        else:
            tasks[("product",)] = pool.submit(mt_text, client, model, raw_product, meter, True, cat)
        results = {k: (f.result() if f is not None else None) for k, f in tasks.items()}

    errors: list[str] = []
    attempts = 1
    for key, res in results.items():
        if res is None:
            continue
        label = "" if key[0] == "msg" else f"{key[0]}{'/' + str(key[1]) if len(key) > 1 else ''}: "
        errors += [f"{label}{e}" for e in res[1]]
        attempts = max(attempts, res[2])
    out: dict[str, Any] = {f: results[("profile", f)][0] for f in payload["customer_profile"]}
    out["occupation"], out["location"] = results[("occupation",)][0], results[("location",)][0]
    out["alignment_reason"] = results[("alignment",)][0] if ("alignment",) in results else None
    if isinstance(product_json, dict):
        translated = {k: (results[("product", k)][0] if results.get(("product", k)) else v) for k, v in product_json.items()}
        out["product_info"] = json.dumps(translated, ensure_ascii=False, indent=4)
    else:
        out["product_info"] = results[("product",)][0]
    out["messages"] = [results[("msg", n)][0] for n in range(1, len(r["messages"]) + 1)]
    out["flags"] = []
    return {"out": out, "errors": errors, "attempts": attempts, "sections": sections, "long_product": False, "naming": []}


def to_vi_record(r: dict, result: dict, model: str) -> dict:
    """Ghép bản dịch + prompt dựng lại thành bản ghi tiếng Việt."""
    out, sections = result["out"], result["sections"]
    flags = list(out.get("flags") or [])
    persona_vi = GLOSSARY["personas"].get(r["user_persona"])
    if persona_vi is None:
        flags.append("persona not in glossary — kept English")
    if sections:
        info = basic_info(sections)
        info.update(occupation=out.get("occupation") or info.get("occupation"),
                    location=out.get("location") or info.get("location"))
        vi_sections = {"basic_info": json.dumps(info, ensure_ascii=False)}
        vi_sections.update({f: out.get(f) or sections[f] for f in PROFILE_FIELDS})
        vi_sections["language"] = "vietnamese"
        person_vi = rebuild_person(vi_sections)
    else:
        person_vi = ""
    messages = [{"role": m["role"], "content": t} for m, t in zip(r["messages"], out.get("messages", []), strict=False)]
    product_vi = out.get("product_info") or ""
    slots = {"N": str(r["soft_user_made_decision_turn"]), "DIFF": GLOSSARY["difficulty_vi"].get(r["difficulty"], r["difficulty"]),
             "BUY": str(r["buy_propensity"]), "PERSONA": persona_vi or r["user_persona"], "PERSON": person_vi,
             "ID": r["id"], "PRODUCT": product_vi}
    return {
        "id": r["id"], "language": "vietnamese", "source_language": "chinese", "category": r["category"],
        "difficulty": r["difficulty"], "buy_propensity": r["buy_propensity"],
        "soft_user_made_decision_turn": r["soft_user_made_decision_turn"], "requested_length": r["requested_length"],
        "actual_length": r["actual_length"], "aligned_scenario_used": r.get("aligned_scenario_used"),
        "alignment_reason": out.get("alignment_reason"), "user_persona": persona_vi or r["user_persona"],
        "scenario": {"scenario": r["scenario"].get("scenario"), "person_info": person_vi},
        "product": {"scope": r["product"].get("scope"), "product_info": product_vi},
        "user_system_prompt": fill(TEMPLATES["user_vi"], slots),
        "assistant_system_prompt": fill(TEMPLATES["sale_vi"], slots),
        "messages": messages,
        "translation": {"model": model, "attempts": result["attempts"], "checks_passed": not result["errors"],
                        "errors": result["errors"], "flags": flags, "long_product": result["long_product"],
                        "source": "SalesLLM-10k (MIT) — Bairong-Xdynamics"},
    }


# --------------------------------------------------------------------------- #
# Lệnh
# --------------------------------------------------------------------------- #

def get_client():
    from openai import OpenAI

    if LLM_BASE_URL:
        return OpenAI(base_url=LLM_BASE_URL, api_key="EMPTY", max_retries=2, timeout=600)

    from config import get_settings

    return OpenAI(api_key=get_settings().openai_api_key, max_retries=2, timeout=150)


def selftest() -> None:
    n = en_ok = parsed = parse_roundtrip = persona_known = 0
    unparsed, mismatched = [], []
    for r in load_source():
        n += 1
        sections = parse_person(r["scenario"].get("person_info"))
        if sections:
            parsed += 1
            parse_roundtrip += rebuild_person(sections) == r["scenario"]["person_info"]
        else:
            unparsed.append(r["id"])
        if fill(TEMPLATES["user_en"], english_slots(r)) == r["user_system_prompt"] and \
                fill(TEMPLATES["sale_en"], english_slots(r)) == r["assistant_system_prompt"]:
            en_ok += 1
        else:
            mismatched.append(r["id"])
        persona_known += r["user_persona"] in GLOSSARY["personas"]
    print(f"bản ghi: {n}")
    print(f"mẫu prompt tiếng Anh dựng lại KHỚP BYTE với bản gốc: {en_ok}/{n}  (lệch: {mismatched[:3]})")
    print(f"hồ sơ khách tách được: {parsed}/{n}; dựng lại đúng từng byte: {parse_roundtrip}/{parsed}; không tách được: {len(unparsed)}")
    print(f"persona có trong bảng thuật ngữ: {persona_known}/{n}")


# Chỉ tiêu 100 ca cố định: (nhóm, mức khó) → số ca. Cố ý lệch khỏi tỉ lệ tự nhiên (75% là hàng hóa, 5% đối kháng)
# để bộ vàng đủ rộng: nhiều tài chính hơn, nhiều ca khó và đối kháng hơn.
QUOTAS = {
    "products": {"easy": 10, "medium": 12, "hard": 12, "very_hard": 7, "adversarial": 7},
    "bank_deposits": {"easy": 5, "medium": 6, "hard": 6, "very_hard": 3, "adversarial": 4},
    "insurance": {"easy": 4, "medium": 6, "hard": 6, "very_hard": 4, "adversarial": 4},
    "stocks": {None: 3}, "fund_investment": {None: 1},
}
SELECT_MAX_PRODUCT = 3500
# Hội thoại dài tốn token dịch gần tỉ lệ thuận, nhưng ca khó/đối kháng vốn dài (trung vị 24–28 lượt): trần theo mức khó
SELECT_MAX_TURNS = {"easy": 20, "medium": 20, "hard": 26, "very_hard": 30, "adversarial": 30}
RARE = ("stocks", "fund_investment")  # cả bộ chỉ có 4 ca: hạ ngưỡng số lượt tối thiểu để không mất cả nhóm
SELECT_FILE = DIR / "selected_100.json"


def quality_ok(r: dict, sections: dict[str, str] | None) -> bool:
    """Điều kiện tối thiểu để làm ca vàng: hội thoại trọn vẹn, đủ hồ sơ, không quá dài (tốn token dịch)."""
    msgs = r["messages"]
    pr = r["product"]["product_info"] or ""
    return bool(
        sections and all(sections[f].strip() for f in PROFILE_FIELDS) and 40 <= len(pr) <= SELECT_MAX_PRODUCT
        and (6 if r["category"] in RARE else 8) <= len(msgs) <= SELECT_MAX_TURNS.get(r["difficulty"], 20)
        and basic_info(sections).get("gender") in ("male", "female") and age_floor(basic_info(sections).get("age_group"))
        and msgs[-1]["role"] == "assistant" and msgs[0]["role"] == "user"
        and all(m["content"] and m["content"].strip() for m in msgs)
        and int(r["soft_user_made_decision_turn"]) <= len(msgs) - 1  # khách đã chốt ý trước khi hội thoại kết thúc
        and sum(len(m["content"]) for m in msgs) / len(msgs) >= 25   # không toàn câu cụt
        and not HAN.search(r["user_persona"]) and r["difficulty"] in QUOTAS["products"]
    )


def facets(r: dict, sections: dict[str, str]) -> dict[str, str]:
    info = basic_info(sections)
    age = age_floor(info.get("age_group")) or 0
    occupation = str(info.get("occupation", "")).lower()
    return {
        "gender": str(info.get("gender")),
        "age": "<35" if age < 35 else "35-49" if age < 50 else "50-59" if age < 60 else "60+",
        "buy": str(r["buy_propensity"]),
        "aligned": str(r.get("aligned_scenario_used")),
        "length": "ngắn" if len(r["messages"]) <= 10 else "vừa" if len(r["messages"]) <= 20 else "dài",
        "occupation": re.sub(r"^(retired|senior|junior|chief)\s+", "", occupation)[:24],
        "location": str(info.get("location", ""))[:12],
        "decision": "sớm" if int(r["soft_user_made_decision_turn"]) <= 5 else "giữa" if int(r["soft_user_made_decision_turn"]) <= 11 else "muộn",
    }


FACET_WEIGHT = {"age": 1.5, "length": 1.5}
# Tỷ lệ mục tiêu (nữ ≈ 40% như dữ liệu gốc; ca kịch bản cố tình lệch nhu cầu 15%, nhiều gấp đôi tự nhiên): ca nào kéo
# bộ chọn về gần tỷ lệ này được thưởng điểm — hiệu quả hơn 1/(1+số lượng), vốn giảm quá nhanh khi bộ chọn lớn dần.
TARGET_SHARE = {"gender": {"female": 0.40, "male": 0.60}, "aligned": {"True": 0.70, "False": 0.15, "None": 0.15}}
TARGET_WEIGHT = 10.0


def select_cases() -> dict[str, Any]:
    """Chọn tham lam trong từng ô (nhóm × mức khó): ca nào thêm nhiều giá trị chưa có nhất (giới, tuổi, xu hướng mua,
    độ lệch kịch bản, độ dài, nghề, nơi ở, thời điểm chốt) thì được chọn trước; không trùng sản phẩm."""
    pool: dict[tuple, list[tuple[dict, dict]]] = {}
    for r in load_source():
        sections = parse_person(r["scenario"].get("person_info"))
        if quality_ok(r, sections):
            pool.setdefault((r["category"], r["difficulty"]), []).append((r, facets(r, sections)))
            pool.setdefault((r["category"], None), []).append((r, facets(r, sections)))
    rng = random.Random(20261008)
    for cands in pool.values():
        cands.sort(key=lambda c: c[0]["id"])
        rng.shuffle(cands)
    seen: dict[str, Counter] = {}
    chosen: list[tuple[dict, dict]] = []
    used_products: set[str] = set()
    shortfall = []

    def pick(cell: tuple, count: int) -> int:
        taken = 0
        for _ in range(count):
            best, best_score = None, -1.0
            for cand in pool.get(cell, []):
                r, fa = cand
                key = (r["product"]["product_info"] or "")[:200]
                if key in used_products or any(r["id"] == c[0]["id"] for c in chosen):
                    continue
                score = sum(FACET_WEIGHT.get(f, 1.0) / (1 + seen.get(f, Counter())[v]) for f, v in fa.items())
                for f, targets in TARGET_SHARE.items():
                    share = seen.get(f, Counter())[fa[f]] / (len(chosen) + 1)
                    score += TARGET_WEIGHT * (targets.get(fa[f], 0.0) - share)
                score += (30 - len(r["messages"])) / 60  # cùng độ đa dạng thì chọn ca ngắn hơn (đỡ tốn token)
                if score > best_score:
                    best, best_score = cand, score
            if best is None:
                break
            chosen.append(best)
            used_products.add((best[0]["product"]["product_info"] or "")[:200])
            for f, v in best[1].items():
                seen.setdefault(f, Counter())[v] += 1
            taken += 1
        return taken

    for category, levels in QUOTAS.items():
        for level, count in levels.items():
            got = pick((category, level), count)
            if got < count:
                shortfall.append((category, level, count - got))
    for category, level, missing in shortfall:  # thiếu ca ở ô khó: bù từ cùng nhóm, ưu tiên mức khó còn lại
        pick((category, None), missing)
    total = len(chosen)
    if total < 100:  # vẫn thiếu: bù từ nhóm lớn nhất
        pick(("products", None), 100 - total)
    chosen.sort(key=lambda c: (list(QUOTAS).index(c[0]["category"]), c[0]["difficulty"], c[0]["id"]))
    ids = [c[0]["id"] for c in chosen]
    stats = {
        "total": len(ids), "shortfall_filled": shortfall,
        "category": dict(Counter(c[0]["category"] for c in chosen)),
        "difficulty": dict(Counter(c[0]["difficulty"] for c in chosen)),
        **{f: dict(Counter(c[1][f] for c in chosen)) for f in ("gender", "age", "buy", "aligned", "length", "decision")},
        "distinct_products": len(used_products), "distinct_occupations": len({c[1]["occupation"] for c in chosen}),
        "distinct_locations": len({c[1]["location"] for c in chosen}),
        "selection_rules": {"quotas": {k: {str(a): b for a, b in v.items()} for k, v in QUOTAS.items()},
                            "min_quality": "hồ sơ khách đủ cả 4 mục, có giới tính và tuổi; product_info 40–3500 ký tự; 8 đến trần theo mức khó (dễ/trung bình 20, khó 26, rất khó/đối kháng 30; nhóm hiếm: từ 6); mở đầu là khách, kết thúc là sale; "
                                           "không lượt rỗng; TB ≥ 25 ký tự/lượt; lượt chốt ý nằm trước lượt cuối"},
    }
    SELECT_FILE.write_text(json.dumps({"ids": ids, "stats": stats}, ensure_ascii=False, indent=1), encoding="utf-8")
    return stats


def cost_of(counter: Counter, model: str) -> float:
    p_in, p_cached, p_out = PRICES.get(model, (0.0, 0.0, 0.0))  # mô hình mở tự chạy: không tính tiền API
    fresh = counter["prompt"] - counter["cached"]
    return (fresh * p_in + counter["cached"] * p_cached + counter["completion"] * p_out) / 1e6


def run_batch(model: str, records: list[dict], out_path: Path, workers: int, meter: Meter,
              feedback: dict[str, list[str]] | None = None) -> list[dict]:
    client = get_client()
    done: dict[str, dict] = {}
    if out_path.exists():
        for row in read_jsonl(out_path):  # chạy lại thì dịch tiếp các ca chưa đạt; bản ghi sau thay bản ghi trước
            done[row["id"]] = row
    done = {i: row for i, row in done.items() if row["translation"]["checks_passed"]}
    todo = [r for r in records if r["id"] not in done]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    with out_path.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(translate_record_mt if STRATEGY == "mt" else translate_record, client, model, r, meter,
                               (feedback or {}).get(r['id'])): r for r in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            r = futures[fut]
            try:
                row = to_vi_record(r, fut.result(), model)
            except QuotaExhaustedError as exc:
                for pending in futures:
                    pending.cancel()
                raise SystemExit(f"DỪNG: {exc}. Đã lưu {len(done)} bản ghi đạt kiểm tra.") from exc
            except Exception as exc:  # noqa: BLE001 — ghi lỗi, không dừng cả lô
                row = {"id": r["id"], "translation": {"model": model, "checks_passed": False, "attempts": 0,
                                                      "errors": [f"{type(exc).__name__}: {str(exc)[:160]}"], "flags": []}}
            with lock:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                done[row["id"]] = row
            if i % 25 == 0 or len(todo) <= 25:
                ok = sum(v["translation"]["checks_passed"] for v in done.values())
                print(f"[{model}] {i}/{len(todo)} mới · đạt kiểm tra {ok}/{len(done)}", flush=True)
    return [done[r["id"]] for r in records]


JUDGE_SYSTEM = """You are a senior bilingual (Chinese-Vietnamese) QA reviewer for finance and e-commerce sales-training content. Compare the Chinese source with the Vietnamese translation of ONE sales dialogue.
Score each criterion 1-5 (5 = excellent, 3 = usable with edits, 1 = unacceptable):
- adequacy: all facts, numbers, conditions and hedges preserved; nothing added or lost.
- fluency: natural, idiomatic SPOKEN Vietnamese as used in Vietnam (not machine-translated, not written-style).
- terminology: finance/insurance/e-commerce terms are the standard Vietnamese ones; product names consistent.
- register: pronouns/titles consistent and appropriate for the customer's age and gender throughout.
List concrete errors only (max 8). Output JSON: {"adequacy":int,"fluency":int,"terminology":int,"register":int,"errors":[{"where":"message N|product_info|profile","type":"mistranslation|omission|addition|terminology|register|number|fluency","detail":"short, quote the source and the translation"}],"summary":"one sentence"}"""


def read_jsonl(path: Path) -> list[dict]:
    """Đọc jsonl; file được ghi nối khi chạy lại nên cùng một id có thể xuất hiện nhiều lần — giữ bản cuối."""
    latest: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            latest[row["id"]] = row
    return list(latest.values())


def judge_rows(rows: list[dict], workers: int, meter: Meter) -> list[dict]:
    client = get_client()
    sources = {r["id"]: r for r in load_source({row["id"] for row in rows})}

    def one(row: dict) -> dict:
        src = sources[row["id"]]
        body = {"customer_profile_zh": src["scenario"].get("person_info"), "product_info_source": src["product"]["product_info"],
                "dialogue": [{"n": i + 1, "role": m["role"], "zh": m["content"], "vi": v["content"]}
                             for i, (m, v) in enumerate(zip(src["messages"], row["messages"], strict=False))],
                "product_info_vi": row["product"]["product_info"], "profile_vi": row["scenario"]["person_info"]}
        try:
            return {"id": row["id"], **call_json(client, JUDGE_MODEL, JUDGE_SYSTEM, json.dumps(body, ensure_ascii=False),
                                                 meter, "judge")}
        except Exception as exc:  # noqa: BLE001
            if (fatal := fatal_api_error(exc)) is not None:
                raise fatal from exc
            return {"id": row["id"], "error": f"{type(exc).__name__}: {str(exc)[:120]}"}

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, [r for r in rows if r.get("messages")]))


def needs_repair(row: dict, j: dict | None) -> bool:
    if not row["translation"]["checks_passed"] or j is None or "error" in j:
        return True
    serious = {"omission", "addition", "number"}
    return min(j["adequacy"], j["terminology"]) <= 3 or any(e.get("type") in serious for e in j.get("errors", []))


def feedback_of(row: dict, j: dict | None) -> list[str]:
    notes = list(row["translation"]["errors"])
    if j and "error" not in j:
        notes += [f"reviewer: {e.get('where')}: {e.get('type')}: {e.get('detail')}" for e in j.get("errors", [])]
    return notes


def cmd_judge(inp: str, out: str, workers: int) -> None:
    meter = Meter()
    try:
        results = judge_rows(read_jsonl(Path(inp)), workers, meter)
    except QuotaExhaustedError as exc:
        raise SystemExit(f"DỪNG: {exc}") from exc
    Path(out).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in results) + "\n", encoding="utf-8")
    total = sum(meter.data.values(), Counter())
    ok = [x for x in results if "error" not in x]
    print(f"chấm {len(ok)}/{len(results)} bản ghi · TB adequacy {statistics.fmean(x['adequacy'] for x in ok):.2f} · "
          f"fluency {statistics.fmean(x['fluency'] for x in ok):.2f} · terminology {statistics.fmean(x['terminology'] for x in ok):.2f} · "
          f"register {statistics.fmean(x['register'] for x in ok):.2f} · ${cost_of(total, JUDGE_MODEL):.2f}")


def cmd_repair(model: str, translated: str, judged: str, out: str, workers: int) -> None:
    rows = {r["id"]: r for r in read_jsonl(Path(translated))}
    judges = {j["id"]: j for j in read_jsonl(Path(judged))}
    flagged = {i: feedback_of(r, judges.get(i)) for i, r in rows.items() if needs_repair(r, judges.get(i))}
    print(f"cần dịch lại {len(flagged)}/{len(rows)} bản ghi")
    if not flagged:
        return
    meter = Meter()
    records = list(load_source(set(flagged)))
    run_batch(model, records, Path(out), workers, meter, feedback=flagged)
    total = sum(meter.data.values(), Counter())
    print(f"dịch lại xong · ${cost_of(total, model):.2f}")


def cmd_finalize(translated: str, judged: str, repaired: str | None, judged_repaired: str | None, out: str) -> None:
    rows = {r["id"]: r for r in read_jsonl(Path(translated))}
    judges = {j["id"]: j for j in read_jsonl(Path(judged))}
    fixed = {r["id"]: r for r in read_jsonl(Path(repaired))} if repaired and Path(repaired).exists() else {}
    fixed_judges = {j["id"]: j for j in read_jsonl(Path(judged_repaired))} if judged_repaired and Path(judged_repaired).exists() else {}
    ids = [i for i in json.loads(SELECT_FILE.read_text(encoding="utf-8"))["ids"] if i in rows]
    final = []
    for i in ids:
        row, j, stage = rows[i], judges.get(i), "first"
        if i in fixed and fixed[i]["translation"]["checks_passed"]:
            new_j = fixed_judges.get(i)
            old_score = (j or {}).get("adequacy", 0) + (j or {}).get("terminology", 0)
            new_score = (new_j or {}).get("adequacy", 0) + (new_j or {}).get("terminology", 0)
            if not row["translation"]["checks_passed"] or new_score >= old_score:  # chỉ nhận bản sửa nếu không tệ hơn
                row, j, stage = fixed[i], new_j, "repaired"
        row = dict(row)
        row["translation"] = {**row["translation"], "stage": stage,
                              "review": {k: j[k] for k in ("adequacy", "fluency", "terminology", "register", "summary") if j and k in j},
                              "review_errors": (j or {}).get("errors", [])}
        final.append(row)
    Path(out).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in final) + "\n", encoding="utf-8")
    scored = [x for x in final if x["translation"]["review"]]
    print(f"đã ghi {len(final)} bản ghi → {out}")
    print(f"qua kiểm tra tự động: {sum(x['translation']['checks_passed'] for x in final)}/{len(final)} · "
          f"sửa lại: {sum(x['translation']['stage'] == 'repaired' for x in final)}")
    if scored:
        for key in ("adequacy", "fluency", "terminology", "register"):
            print(f"  {key}: {statistics.fmean(x['translation']['review'][key] for x in scored):.2f}/5")


def qa_stats(rows: list[dict], sources: dict[str, dict]) -> dict[str, Any]:
    """Chỉ số kiểm định bản dịch, tính hoàn toàn bằng mã (không gọi mô hình) từ bản ghi tiếng Việt và nguồn tiếng Trung."""
    leftovers, gloss_hit, gloss_total, pronoun_bad = [], 0, 0, []
    ratios, empty, vnd, dollar = [], 0, 0, 0
    numbers_missing = 0
    for row in rows:
        src = sources[row["id"]]
        texts = {"product": row["product"]["product_info"], "person": row["scenario"]["person_info"],
                 "user_prompt": row["user_system_prompt"], "sale_prompt": row["assistant_system_prompt"]}
        texts.update({f"message {i + 1}": m["content"] for i, m in enumerate(row["messages"])})
        leftovers += [(row["id"], where) for where, text in texts.items() if text and HAN.search(text)]
        empty += sum(not m["content"].strip() for m in row["messages"])
        pins = [(zh, vi.lower()) for zh, vi in glossary_pins(src.get("category"))]
        info = basic_info(parse_person(src["scenario"].get("person_info")) or {"basic_info": "{}"})
        words = address_words(info.get("age_group"), info.get("gender"))
        for m_src, m_vi in zip(src["messages"], row["messages"], strict=False):
            zh, vi = expand_units(m_src["content"]), m_vi["content"]
            for term, short in pins:
                if term in zh:
                    gloss_total += 1
                    gloss_hit += short in vi.lower()
            if "越南" not in zh and VND.search(vi):
                vnd += 1
            dollar += bool(DOLLAR.search(vi) and not DOLLAR_SRC.search(zh))
            if missing_numbers(zh, vi):
                numbers_missing += 1
            if len(zh) > 8:
                ratios.append(len(vi) / len(zh))
            if m_src["role"] == "assistant" and re.search(r"\b(?:[Tt]ôi|[Bb]ạn|[Qq]uý khách|[Cc]húng tôi)\b(?!\s+bè)", vi):
                pronoun_bad.append((row["id"], "sale dùng tôi/bạn/quý khách"))
            if m_src["role"] == "user" and CUSTOMER_SELF_EM.search(vi):
                pronoun_bad.append((row["id"], "khách tự xưng em"))
            if m_src["role"] == "user" and words["customer_self"] != "tôi" and re.search(r"\b[Tt]ôi\b", vi):
                pronoun_bad.append((row["id"], f"khách {words['customer_self']} xưng tôi"))

    return {
        "records": len(rows), "messages": sum(len(r["messages"]) for r in rows),
        "passed_auto_checks": sum(r["translation"]["checks_passed"] for r in rows),
        "retried_records": sum(r["translation"].get("attempts", 1) > 1 for r in rows),
        "records_with_errors": [{"id": r["id"], "errors": r["translation"]["errors"][:4]} for r in rows if not r["translation"]["checks_passed"]],
        "chinese_leftover_fields": len(leftovers), "chinese_leftover_examples": leftovers[:10],
        "empty_messages": empty, "messages_with_missing_numbers": numbers_missing, "messages_with_vnd_currency": vnd,
        "messages_with_dollar_currency": dollar,
        "glossary_terms_in_source": gloss_total, "glossary_terms_kept": gloss_hit,
        "glossary_adherence": round(gloss_hit / gloss_total, 4) if gloss_total else None,
        "pronoun_violations": len(pronoun_bad), "pronoun_violation_examples": pronoun_bad[:10],
        "length_ratio_vi_over_zh": {"median": round(statistics.median(ratios), 2) if ratios else None,
                                    "p5": round(sorted(ratios)[int(0.05 * len(ratios))], 2) if ratios else None,
                                    "p95": round(sorted(ratios)[int(0.95 * len(ratios))], 2) if ratios else None,
                                    "min": round(min(ratios), 2) if ratios else None},
    }


SERVED_MODEL_IDS = {"hunyuan-mt": "tencent/Hunyuan-MT-7B", "qwen3-32b": "Qwen/Qwen3-32B-AWQ"}  # khớp kaggle/mt_job.py
SPEAKER = {"user": "Khách", "assistant": "Sale"}


def readable_record(row: dict) -> dict:
    """Bản ghi để người đọc: thông tin ca → hồ sơ khách tách mục → hội thoại đánh số lượt → kiểm định → prompt dài ở cuối.

    Không mất dữ liệu: `source.person_info` giữ nguyên chuỗi hồ sơ gốc (đã dịch) mà hai system prompt dựng từ đó.
    """
    sections = parse_person(row["scenario"].get("person_info")) or {}
    product = row["product"].get("product_info") or ""
    try:
        product_info: Any = json.loads(product) if product.lstrip().startswith("{") else product
    except ValueError:
        product_info = product
    return {
        "id": row["id"],
        "category": row["category"],
        "difficulty": row["difficulty"],
        "buy_propensity": row["buy_propensity"],
        "decision_turn": row["soft_user_made_decision_turn"],  # số thứ tự tin nhắn (1-based) khách nên nêu quyết định
        "num_messages": len(row["messages"]),
        "customer": {"persona_type": row["user_persona"], "basic_info": basic_info(sections) if sections else {},
                     **{field: sections[field] for field in PROFILE_FIELDS if sections.get(field)}},
        "product": {"scope": row["product"].get("scope"), "info": product_info},
        "alignment": {"aligned_scenario_used": row.get("aligned_scenario_used"), "reason": row.get("alignment_reason")},
        "conversation": [{"turn": n, "role": m["role"], "speaker": SPEAKER[m["role"]], "content": m["content"]}
                         for n, m in enumerate(row["messages"], 1)],
        "translation": row["translation"],
        "source": {"language": row.get("language"), "source_language": row.get("source_language"),
                   "scenario": row["scenario"].get("scenario"), "requested_length": row.get("requested_length"),
                   "actual_length": row.get("actual_length"), "person_info": row["scenario"].get("person_info")},
        "system_prompts": {"customer": row["user_system_prompt"], "sales": row["assistant_system_prompt"]},
    }


def cmd_package(translated: str, out: str, qa_out: str) -> None:
    """Gom bản dịch (mới nhất của mỗi id) theo đúng thứ tự 100 ca đã chọn → file cuối + chỉ số kiểm định."""
    latest = {r["id"]: r for r in read_jsonl(Path(translated))}
    ids = [i for i in json.loads(SELECT_FILE.read_text(encoding="utf-8"))["ids"] if i in latest]
    rows = [latest[i] for i in ids if "messages" in latest[i]]
    for row in rows:  # tên phục vụ trong vLLM → định danh công khai của mô hình, để bản ghi tự nói rõ nguồn gốc
        row["translation"]["model"] = SERVED_MODEL_IDS.get(row["translation"]["model"], row["translation"]["model"])
    sources = {r["id"]: r for r in load_source(set(ids))}
    Path(out).write_text(json.dumps([readable_record(r) for r in rows], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stats = qa_stats(rows, sources)
    stats["missing_ids"] = [i for i in json.loads(SELECT_FILE.read_text(encoding="utf-8"))["ids"] if i not in latest]
    Path(qa_out).write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"đã ghi {len(rows)}/100 bản ghi → {out}")
    print(json.dumps({k: v for k, v in stats.items() if not isinstance(v, list)}, ensure_ascii=False, indent=1))


def mt_repair_rows(client, model: str | None, rows: list[dict], sources: dict[str, dict], workers: int = 8) -> dict[str, int]:
    """Sửa tại chỗ các bản ghi đã dịch: sửa nhãn tiền bằng quy tắc, kiểm tra lại từng tin, chỉ dịch lại tin còn lỗi.

    client=None: chạy khô (chỉ sửa nhãn + kiểm tra lại) để đo trước số tin cần dịch lại. Lỗi ở hồ sơ/sản phẩm giữ nguyên.
    """
    from concurrent.futures import ThreadPoolExecutor

    meter, stats = Meter(), Counter()
    jobs = []
    for row in rows:
        src = sources[row["id"]]
        info = basic_info(parse_person(src["scenario"].get("person_info")) or {"basic_info": "{}"})
        words, cat = address_words(info.get("age_group"), info.get("gender")), src.get("category")
        must_all = {t: v for t, v in MUST_KEEP.items() if "banking" in CATEGORY_DOMAINS.get(cat, ())}
        row["_msg_errors"] = {}
        for n, (m_src, m_vi) in enumerate(zip(src["messages"], row["messages"], strict=True), 1):
            zh, expanded = m_src["content"], expand_units(m_src["content"])
            fixed = normalize_terms(normalize_currency(m_vi["content"], expanded + "\n" + zh), zh)
            stats["relabelled"] += fixed != m_vi["content"]
            m_vi["content"] = fixed
            errors = check_message(f"message {n}", m_src["role"], expanded, fixed, {t: v for t, v in must_all.items() if t in zh},
                                   words)
            row["_msg_errors"][n] = errors
            if errors:
                stats["failing_before"] += 1
                jobs.append((row, n, m_src["role"], zh, words, cat))
    if client is not None:
        def redo(job):
            row, n, role, zh, words, cat = job
            return job, mt_message(client, model, n, role, zh, words, meter, cat)

        with ThreadPoolExecutor(workers) as pool:
            for (row, n, *_), (out, errors, _used) in pool.map(redo, jobs):
                if len(errors) < len(row["_msg_errors"][n]):
                    row["messages"][n - 1]["content"], row["_msg_errors"][n] = out, errors
                    row["translation"].setdefault("repaired_messages", []).append(n)
                    stats["improved"] += 1
    for row in rows:
        other = [e for e in row["translation"]["errors"] if not e.startswith("message ")]
        row["translation"]["errors"] = [e for n in sorted(row["_msg_errors"]) for e in row["_msg_errors"][n]] + other
        row["translation"]["checks_passed"] = not row["translation"]["errors"]
        stats["failing_after"] += sum(bool(v) for v in row["_msg_errors"].values())
        del row["_msg_errors"]
    stats["records_passing"] = sum(r["translation"]["checks_passed"] for r in rows)
    return dict(stats)


def cmd_mt_repair(model: str | None, translated: str, out: str, workers: int) -> None:
    rows = [r for r in read_jsonl(Path(translated)) if "messages" in r]
    sources = {r["id"]: r for r in load_source({r["id"] for r in rows})}
    stats = mt_repair_rows(get_client() if model else None, model, rows, sources, workers)
    Path(out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))


def run(model: str, limit: int | None, workers: int, out: str, ids_file: str | None, only: int | None) -> None:
    if ids_file:
        ids = json.loads(Path(ids_file).read_text(encoding="utf-8"))["ids"]
        ids = ids[:only] if only else ids
        by_id = {r["id"]: r for r in load_source(set(ids))}
        records = [by_id[i] for i in ids]
    else:
        records = list(load_source(limit=limit))
    meter = Meter()
    t0 = time.perf_counter()
    rows = run_batch(model, records, Path(out), workers, meter)
    total = sum(meter.data.values(), Counter())
    ok = sum(r["translation"]["checks_passed"] for r in rows)
    print(f"xong {len(rows)} bản ghi trong {time.perf_counter() - t0:.0f}s · đạt kiểm tra {ok} · "
          f"chi phí lượt này ${cost_of(total, model):.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    sub.add_parser("select")
    j = sub.add_parser("judge")
    j.add_argument("--input", required=True)
    j.add_argument("--out", required=True)
    j.add_argument("--workers", type=int, default=6)
    rp = sub.add_parser("repair")
    rp.add_argument("--model", default="gpt-4.1")
    rp.add_argument("--translated", required=True)
    rp.add_argument("--judged", required=True)
    rp.add_argument("--out", required=True)
    rp.add_argument("--workers", type=int, default=6)
    mr = sub.add_parser("mt-repair", help="sửa nhãn tiền + dịch lại riêng các tin còn lỗi (không --model = chạy khô)")
    mr.add_argument("--translated", required=True)
    mr.add_argument("--out", required=True)
    mr.add_argument("--model")
    mr.add_argument("--workers", type=int, default=8)
    pk = sub.add_parser("package")
    pk.add_argument("--translated", required=True)
    pk.add_argument("--out", required=True)
    pk.add_argument("--qa-out", required=True)
    fz = sub.add_parser("finalize")
    fz.add_argument("--translated", required=True)
    fz.add_argument("--judged", required=True)
    fz.add_argument("--repaired")
    fz.add_argument("--judged-repaired")
    fz.add_argument("--out", required=True)
    run_p = sub.add_parser("run")
    run_p.add_argument("--model", default="gpt-4.1-mini")
    run_p.add_argument("--limit", type=int)
    run_p.add_argument("--workers", type=int, default=8)
    run_p.add_argument("--out", default=str(DIR / "full" / "selling_skill_vi.jsonl"))
    run_p.add_argument("--ids-file", help="selected_100.json: chỉ dịch các ca này, theo thứ tự trong file")
    run_p.add_argument("--only", type=int, help="chỉ dịch N ca đầu của --ids-file (chạy thử)")
    args = ap.parse_args()
    if args.cmd == "selftest":
        selftest()
    elif args.cmd == "select":
        print(json.dumps(select_cases(), ensure_ascii=False, indent=1))
    elif args.cmd == "judge":
        cmd_judge(args.input, args.out, args.workers)
    elif args.cmd == "repair":
        cmd_repair(args.model, args.translated, args.judged, args.out, args.workers)
    elif args.cmd == "mt-repair":
        cmd_mt_repair(args.model, args.translated, args.out, args.workers)
    elif args.cmd == "package":
        cmd_package(args.translated, args.out, args.qa_out)
    elif args.cmd == "finalize":
        cmd_finalize(args.translated, args.judged, args.repaired, args.judged_repaired, args.out)
    else:
        run(args.model, args.limit, args.workers, args.out, args.ids_file, args.only)


if __name__ == "__main__":
    main()
