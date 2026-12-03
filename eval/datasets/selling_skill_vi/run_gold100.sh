#!/usr/bin/env bash
# Chạy trọn quy trình tạo bộ vàng 100 ca tiếng Việt (GPT-4.1). Có thể chạy lại: các bước dịch tiếp tục từ chỗ đã xong.
# Cần OPENAI_API_KEY trong .env và file SalesLLM-10k gốc ở thư mục gốc dự án. Chi phí dự kiến 6–10 USD.
set -euo pipefail
cd "$(dirname "$0")/../../.."
PY=./.venv/Scripts/python.exe
T="$PY eval/translate_selling_vi.py"
D=eval/datasets/selling_skill_vi
G=$D/gold100
export PYTHONIOENCODING=utf-8
mkdir -p "$G"

$T run     --model gpt-4.1 --ids-file $D/selected_100.json --workers 8 --out $G/translated.jsonl
$T judge   --input $G/translated.jsonl --out $G/judge.jsonl
$T repair  --model gpt-4.1 --translated $G/translated.jsonl --judged $G/judge.jsonl --out $G/repaired.jsonl
if [ -s $G/repaired.jsonl ]; then
  $T judge --input $G/repaired.jsonl --out $G/judge_repaired.jsonl
  $T finalize --translated $G/translated.jsonl --judged $G/judge.jsonl --repaired $G/repaired.jsonl \
              --judged-repaired $G/judge_repaired.jsonl --out $D/selling_skill_vi_100.jsonl
else
  $T finalize --translated $G/translated.jsonl --judged $G/judge.jsonl --out $D/selling_skill_vi_100.jsonl
fi
echo GOLD100_DONE
