# %% [markdown]
# # Dịch SalesLLM-10k Trung → Việt bằng mô hình mã nguồn mở (không dùng GPT)
#
# Chạy bằng `python eval/kaggle_job.py push …` (tạo dataset riêng tư + đẩy notebook, GPU 2×T4 + Internet).
# Đầu vào là dataset `job.json` + `records.jsonl` + `translate_selling_vi.py` + `selling_skill_vi/`.
# Đầu ra: `/kaggle/working/result.json` (+ nhật ký máy chủ `vllm_*.log`, và `translated.jsonl` khi chạy thật).
#
# Chế độ trong job.json: `bakeoff` (so sánh Hunyuan-MT-7B với Qwen3-32B-AWQ trên vài lượt khó), `run` (dịch thật),
# `repair` (chỉ dịch lại các tin còn lỗi trong `previous.jsonl` — bản dịch lần trước).

# %% cài đặt vLLM
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

WORK = Path("/kaggle/working")
RESULT = WORK / "result.json"
result: dict = {"stages": []}


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def save(**extra):
    result.update(extra)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


job_file = next(Path("/kaggle/input").rglob("job.json"))
DATA = job_file.parent
JOB = json.loads(job_file.read_text(encoding="utf-8"))
log("job:", JOB, "| data:", DATA)
log(subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout.strip())

started = time.time()
# transformers ghim 4.56.0 theo yêu cầu của Hunyuan-MT; để pip tự chọn thì kéo lên 5.x, không tương thích vLLM 0.10.2
pip = subprocess.run([sys.executable, "-m", "pip", "install", "-q", JOB.get("vllm", "vllm==0.10.2"),
                      JOB.get("transformers", "transformers==4.56.0"), "openai"], capture_output=True, text=True)
log(f"pip exit={pip.returncode} sau {time.time() - started:.0f}s")
if pip.returncode:
    print(pip.stderr[-3000:])
    save(fatal="pip install thất bại", pip_tail=pip.stderr[-3000:])
    raise SystemExit(1)
ver = subprocess.run([sys.executable, "-c", "import vllm, torch, transformers; print(vllm.__version__, torch.__version__, "
                     "transformers.__version__)"], capture_output=True, text=True)
log("phiên bản:", (ver.stdout or ver.stderr).strip()[-300:])
save(versions=(ver.stdout or ver.stderr).strip()[-300:])

# %% máy chủ mô hình
MODELS = {
    # Hunyuan-MT-7B: mô hình dịch máy chuyên dụng của Tencent (WMT25 hạng nhất 30/31 cặp), fp16 ≈ 15 GB → chia 2 GPU
    "hunyuan": {"hf": "tencent/Hunyuan-MT-7B", "served": "hunyuan-mt", "args": ["--trust-remote-code"]},
    # Qwen3-32B-AWQ: mô hình ngôn ngữ đa năng 32B lượng tử 4 bit, ≈ 19 GB
    "qwen32": {"hf": "Qwen/Qwen3-32B-AWQ", "served": "qwen3-32b", "args": ["--quantization", "awq"]},
}
PORT = 8000
BASE = f"http://127.0.0.1:{PORT}/v1"


def start_server(key: str, parallel: str = "tensor", eager: bool = True):
    spec = MODELS[key]
    flag = "--tensor-parallel-size" if parallel == "tensor" else "--pipeline-parallel-size"
    cmd = [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--model", spec["hf"], "--served-model-name", spec["served"],
           "--dtype", "half", flag, "2", "--max-model-len", str(JOB.get("max_len", 8192)), "--gpu-memory-utilization", "0.90",
           "--max-num-seqs", str(JOB.get("max_seqs", 16)), *(["--enforce-eager"] if eager else []), "--port", str(PORT),
           *spec["args"]]
    env = dict(os.environ, VLLM_USE_V1="0", NCCL_P2P_DISABLE="1", NCCL_IB_DISABLE="1", TOKENIZERS_PARALLELISM="false")
    tag = f"{key}_{parallel}_{'eager' if eager else 'graph'}"
    logf = open(WORK / f"vllm_{tag}.log", "w")  # noqa: SIM115 — mở suốt vòng đời máy chủ
    proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < JOB.get("boot_timeout_s", 1500):
        if proc.poll() is not None:
            tail = (WORK / f"vllm_{tag}.log").read_text(errors="replace")[-2500:]
            return None, f"máy chủ thoát mã {proc.returncode}: {tail}"
        try:
            urllib.request.urlopen(f"{BASE}/models", timeout=3)
            log(f"{key} ({parallel}) sẵn sàng sau {time.time() - t0:.0f}s")
            return proc, ""
        except Exception:  # noqa: BLE001 — chưa lên
            time.sleep(8)
    stop_server(proc)
    return None, "quá hạn chờ máy chủ khởi động"


def stop_server(proc):
    if proc is None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=60)
    except Exception:  # noqa: BLE001
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:  # noqa: BLE001
            pass
    time.sleep(12)  # chờ GPU nhả bộ nhớ trước khi nạp mô hình khác


def serve(key: str):
    """Thử lần lượt: chia tensor có CUDA graph (nhanh nhất) → chia tensor chế độ eager → chia theo tầng."""
    plans = [("tensor", not JOB.get("graphs", False)), ("tensor", True), ("pipeline", True)]
    for parallel, eager in plans:
        proc, err = start_server(key, parallel, eager)
        if proc:
            return proc, f"{parallel}/{'eager' if eager else 'graph'}"
        log(f"{key} {parallel} eager={eager} thất bại:", err[-600:])
        result["stages"].append({"stage": f"serve_{key}_{parallel}_{eager}", "error": err[-2000:]})
        save()
    return None, ""


# %% công cụ dịch
# Kaggle bỏ qua thư mục con của dataset nên các file nằm phẳng ở gốc: dựng lại cấu trúc thư mục công cụ dịch cần
SD = WORK / "selling_skill_vi"
(SD / "templates").mkdir(parents=True, exist_ok=True)
for name in ("glossary.json", "selected_100.json"):
    shutil.copy(DATA / name, SD / name)
for name in ("user_en", "sale_en", "user_vi", "sale_vi"):
    shutil.copy(DATA / f"template_{name}.txt", SD / "templates" / f"{name}.txt")
os.environ["SELLING_SOURCE"] = str(DATA / "records.jsonl")
os.environ["SELLING_DIR"] = str(SD)
os.environ["LLM_BASE_URL"] = BASE
os.environ["TRANSLATE_STRATEGY"] = JOB.get("strategy", "chat")  # mt = mô hình dịch máy thuần (Hunyuan-MT)
sys.path.insert(0, str(DATA))
import translate_selling_vi as tv  # noqa: E402
from openai import OpenAI  # noqa: E402

client = OpenAI(base_url=BASE, api_key="EMPTY", timeout=600, max_retries=1)
ZH_PROMPT = "把下面的文本翻译成越南语，不要额外解释。\n\n"
EN_PROMPT = "Translate the following segment into Vietnamese, without additional explanation.\n\n"


def mt(model: str, text: str) -> tuple[str, int]:
    """Một lệnh dịch máy thuần theo mẫu prompt chính thức của Hunyuan-MT."""
    prompt = (ZH_PROMPT if tv.HAN.search(text) else EN_PROMPT) + text
    res = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.7, top_p=0.6,
                                         max_tokens=1500, extra_body={"top_k": 20, "repetition_penalty": 1.05})
    return res.choices[0].message.content.strip(), res.usage.completion_tokens


# %% so sánh
def bakeoff():
    from concurrent.futures import ThreadPoolExecutor

    ids = json.loads((SD / "selected_100.json").read_text(encoding="utf-8"))["ids"]
    picks = [ids[i] for i in JOB.get("bakeoff_records", [0, 40, 80])]
    records = {r["id"]: r for r in tv.load_source(set(picks))}
    out: dict = {"records": picks}
    for key in JOB.get("models", ["hunyuan", "qwen32"]):
        proc, parallel = serve(key)
        if proc is None:
            out[key] = {"error": "không khởi động được máy chủ"}
            save(bakeoff=out)
            continue
        served = MODELS[key]["served"]
        entry: dict = {"parallel": parallel, "cases": []}
        try:
            for rid in picks:
                r = records[rid]
                sections = tv.parse_person(r["scenario"].get("person_info"))
                info = tv.basic_info(sections) if sections else {}
                words = tv.address_words(info.get("age_group"), info.get("gender"))
                head = r["messages"][:JOB.get("bakeoff_messages", 8)]
                case: dict = {"id": rid, "category": r["category"], "difficulty": r["difficulty"], "words": words}
                t0 = time.time()
                if key == "hunyuan":
                    def raw(m):
                        return mt(served, m["content"])

                    def pinned(m):
                        return mt(served, tv.pin_pronouns(m["content"], m["role"], words))

                    with ThreadPoolExecutor(8) as pool:
                        raws, pins = list(pool.map(raw, head)), list(pool.map(pinned, head))
                    case["messages"] = [{"role": m["role"], "zh": m["content"], "raw": a[0], "pinned": b[0]}
                                        for m, a, b in zip(head, raws, pins, strict=True)]
                    case["tokens"] = sum(x[1] for x in raws + pins)
                    case["product_info"] = mt(served, (r["product"]["product_info"] or "")[:900])[0]
                else:
                    meter = tv.Meter()
                    res = tv.translate_record(client, served, r, meter)
                    case["pipeline"] = {"attempts": res["attempts"], "errors": res["errors"], "naming": res["naming"],
                                        "flags": res["out"].get("flags"), "profile": {k: res["out"].get(k) for k in tv.PROFILE_FIELDS},
                                        "product_info": (res["out"].get("product_info") or "")[:900]}
                    case["messages"] = [{"role": m["role"], "zh": m["content"], "vi": v}
                                        for m, v in zip(head, res["out"]["messages"][:len(head)], strict=False)]
                    case["tokens"] = sum(c["completion"] for c in meter.data.values())
                case["seconds"] = round(time.time() - t0, 1)
                entry["cases"].append(case)
                out[key] = entry
                save(bakeoff=out)
        except Exception as exc:  # noqa: BLE001 — giữ kết quả đã có
            entry["error"] = f"{type(exc).__name__}: {exc}"[:600]
            out[key] = entry
            save(bakeoff=out)
        stop_server(proc)
    return out


# %% dịch thật
def full_run():
    key = JOB["model"]
    proc, parallel = serve(key)
    if proc is None:
        save(fatal=f"không khởi động được máy chủ {key}")
        return
    try:
        ids_file = SD / "selected_100.json"
        tv.run(MODELS[key]["served"], None, JOB.get("workers", 12), str(WORK / "translated.jsonl"), str(ids_file), JOB.get("only"))
        save(run={"model": key, "parallel": parallel, "rows": sum(1 for _ in open(WORK / "translated.jsonl", encoding="utf-8"))})
    finally:
        stop_server(proc)


def repair():
    key = JOB["model"]
    proc, parallel = serve(key)
    if proc is None:
        save(fatal=f"không khởi động được máy chủ {key}")
        return
    try:
        tv.cmd_mt_repair(MODELS[key]["served"], str(DATA / "previous.jsonl"), str(WORK / "translated.jsonl"), JOB.get("workers", 12))
        save(repair={"model": key, "parallel": parallel})
    finally:
        stop_server(proc)


if JOB.get("mode") == "bakeoff":
    bakeoff()
elif JOB.get("mode") == "run":
    full_run()
elif JOB.get("mode") == "repair":
    repair()
save(finished=time.strftime("%Y-%m-%d %H:%M:%S"), seconds=round(time.time() - started))
log("XONG")
