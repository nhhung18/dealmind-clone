"""Chạy việc dịch bằng mô hình mã nguồn mở trên GPU Kaggle (2×T4), không dùng GPT.

    python eval/kaggle_job.py push --mode bakeoff            # so sánh Hunyuan-MT-7B và Qwen3-32B-AWQ trên vài lượt khó
    python eval/kaggle_job.py push --mode run --model hunyuan --workers 12
    python eval/kaggle_job.py push --mode repair --previous eval/datasets/selling_skill_vi/kaggle_out/translated.jsonl
    python eval/kaggle_job.py status                         # trạng thái notebook
    python eval/kaggle_job.py fetch                          # tải kết quả về eval/datasets/selling_skill_vi/kaggle_out/

`push` tạo (hoặc cập nhật) dataset riêng tư gồm 100 bản ghi nguồn + công cụ dịch + glossary + mẫu prompt, rồi đẩy notebook
kaggle/mt_job.py chạy nền. Không có khóa bí mật nào được gửi đi: mô hình mở tải thẳng từ Hugging Face.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATASET_SLUG = "salescoach-mt-input"
KERNEL_SLUG = "salescoach-mt-job"
DIR = ROOT / "eval" / "datasets" / "selling_skill_vi"
OUT = DIR / "kaggle_out"
NOTEBOOK = ROOT / "kaggle" / "mt_job.py"


def api_and_user():
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    user = os.getenv("KAGGLE_USERNAME") or getattr(api, "config_values", {}).get("username")
    if not user:
        raise SystemExit("Không xác định được tên người dùng Kaggle — đặt KAGGLE_USERNAME trong .env")
    return api, user


def notebook_json() -> str:
    """Tách file nguồn theo dấu `# %%` thành các ô notebook."""
    cells, kind, buf = [], "code", []

    def flush():
        nonlocal buf
        text = "\n".join(buf).strip("\n")
        if text:
            if kind == "markdown":
                text = "\n".join(line[2:] if line.startswith("# ") else line.lstrip("#") for line in text.splitlines())
            cells.append({"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True),
                          **({"outputs": [], "execution_count": None} if kind == "code" else {})})
        buf = []

    for line in NOTEBOOK.read_text(encoding="utf-8").splitlines():
        if line.startswith("# %%"):
            flush()
            kind = "markdown" if "[markdown]" in line else "code"
        else:
            buf.append(line)
    flush()
    return json.dumps({"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                                                   "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5},
                      ensure_ascii=False)


def build_dataset(folder: Path, job: dict) -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import translate_selling_vi as tv

    ids = json.loads((DIR / "selected_100.json").read_text(encoding="utf-8"))["ids"]
    with (folder / "records.jsonl").open("w", encoding="utf-8") as fh:
        for record in tv.load_source(set(ids)):
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    shutil.copy(ROOT / "eval" / "translate_selling_vi.py", folder / "translate_selling_vi.py")
    # Dataset Kaggle bỏ qua thư mục con → để phẳng ở gốc, notebook tự dựng lại cấu trúc (kaggle/mt_job.py)
    shutil.copy(DIR / "glossary.json", folder / "glossary.json")
    shutil.copy(DIR / "selected_100.json", folder / "selected_100.json")
    for template in (DIR / "templates").glob("*.txt"):
        shutil.copy(template, folder / f"template_{template.name}")
    if job.get("previous"):  # chế độ repair: bản dịch lần trước, notebook chỉ dịch lại các tin còn lỗi
        shutil.copy(job["previous"], folder / "previous.jsonl")
    (folder / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")


def push(job: dict) -> None:
    api, user = api_and_user()
    ref = f"{user}/{DATASET_SLUG}"
    with tempfile.TemporaryDirectory(prefix="mt_input_") as d:
        folder = Path(d)
        build_dataset(folder, job)
        (folder / "dataset-metadata.json").write_text(json.dumps(
            {"title": "SalesCoach MT input", "id": ref, "licenses": [{"name": "MIT"}]}), encoding="utf-8")
        created = api.dataset_create_new(str(folder), public=False, quiet=True)
        error = str(getattr(created, "error", "") or "")
        if error:
            if "exist" not in error.lower() and "already" not in error.lower():
                raise SystemExit(f"Không tạo được dataset: {error}")
            updated = api.dataset_create_version(str(folder), "cập nhật job", quiet=True, delete_old_versions=True)
            if getattr(updated, "error", None):
                raise SystemExit(f"Không cập nhật được dataset: {updated.error}")
    for _ in range(60):
        status = str(api.dataset_status(ref)).lower()
        if "ready" in status:
            break
        if "error" in status:
            raise SystemExit(f"Kaggle xử lý dataset lỗi: {status}")
        time.sleep(5)
    else:
        raise SystemExit("Dataset xử lý quá lâu")
    with tempfile.TemporaryDirectory(prefix="mt_kernel_") as d:
        Path(d, "mt_job.ipynb").write_text(notebook_json(), encoding="utf-8")
        Path(d, "kernel-metadata.json").write_text(json.dumps({
            "id": f"{user}/{KERNEL_SLUG}", "title": KERNEL_SLUG, "code_file": "mt_job.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
            "machine_shape": "NvidiaTeslaT4", "dataset_sources": [ref], "competition_sources": [], "kernel_sources": [],
            "model_sources": []}), encoding="utf-8")
        resp = api.kernels_push(d)
    if getattr(resp, "error", None):
        raise SystemExit(f"Không đẩy được notebook: {resp.error}")
    print(f"Đã đẩy notebook https://www.kaggle.com/code/{user}/{KERNEL_SLUG} · job: {json.dumps(job, ensure_ascii=False)}")


def status() -> str:
    api, user = api_and_user()
    st = api.kernels_status(f"{user}/{KERNEL_SLUG}")
    name = getattr(getattr(st, "status", None), "name", str(getattr(st, "status", st)))
    message = getattr(st, "failure_message", "") or ""
    print(f"{name} {message}".strip())
    return name


def fetch() -> None:
    api, user = api_and_user()
    OUT.mkdir(parents=True, exist_ok=True)
    api.kernels_output(f"{user}/{KERNEL_SLUG}", path=str(OUT), force=True, quiet=True)
    log = OUT / f"{KERNEL_SLUG}.log"
    if log.exists():  # nhật ký Kaggle là mảng JSON các sự kiện: ghi thêm bản văn bản thường để đọc
        try:
            text = "".join(e.get("data", "") for e in json.loads(log.read_text(encoding="utf-8")))
            (OUT / "notebook.txt").write_text(text, encoding="utf-8")
        except ValueError:
            pass
    print("Đã tải về", OUT, [p.name for p in OUT.iterdir()])


def main() -> None:
    if not sys.flags.utf8_mode:  # thư viện kaggle ghi nhật ký bằng bảng mã mặc định của Windows (cp1252) → lỗi với tiếng Việt
        raise SystemExit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("push")
    p.add_argument("--mode", choices=["bakeoff", "run", "repair"], required=True)
    p.add_argument("--previous", help="bản dịch lần trước (bắt buộc với --mode repair)")
    p.add_argument("--model", choices=["hunyuan", "qwen32"], default="hunyuan")
    p.add_argument("--only", type=int)
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--bakeoff-records", type=int, nargs="+", default=[0, 40, 80])
    p.add_argument("--vllm", default="vllm==0.10.2")
    p.add_argument("--strategy", choices=["chat", "mt"], default="mt")
    p.add_argument("--graphs", action="store_true", help="bật CUDA graph (nhanh hơn; tự lùi về eager nếu vLLM lỗi)")
    p.add_argument("--max-seqs", type=int, default=16)
    p.add_argument("--max-len", type=int, default=8192)
    sub.add_parser("status")
    sub.add_parser("fetch")
    args = ap.parse_args()
    if args.cmd == "push":
        job = {"mode": args.mode, "model": args.model, "only": args.only, "workers": args.workers,
               "bakeoff_records": args.bakeoff_records, "vllm": args.vllm, "strategy": args.strategy,
               "graphs": args.graphs, "max_seqs": args.max_seqs, "max_len": args.max_len, "previous": args.previous}
        if args.mode == "repair" and not args.previous:
            ap.error("--mode repair cần --previous")
        push(job)
    elif args.cmd == "status":
        status()
    else:
        fetch()


if __name__ == "__main__":
    main()
