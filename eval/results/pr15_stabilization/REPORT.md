# Nghiệm thu ổn định PR #15 — 2026-10-01

Baseline: `d180105cdeac7cdd651dc6f9db85e83b336f3cd3` + thay đổi chưa commit.
Hai task Anti implementation thành công trong worktree riêng; Codex review diff,
tích hợp, bổ sung kiểm tra CLI/response và sửa token adapter sau phép đo thật.
Không có review độc lập của Anti trên diff cuối sau các bổ sung của Codex.

- **109/109 test đạt**, không skip; Ruff `src tests eval/salesllm` và hai script
  nghiệm thu sạch; `git diff --check` đạt.
- **Text API với Gemini thật:** cây demo `20260930-133049-fbc1`, 6 calls,
  mở phiên → 2 lượt sale → `het_luot` → lưu/đọc lại JSON; gửi thêm bị chặn 409.
  Customer/router không fallback bằng code. Kho tạm được dọn; kho demo giữ nguyên.
- **Benchmark thật:** dataset 1 persona xuất từ đúng cây trên, `vi`, 2 vòng,
  7 calls `gemini-3.5-flash-lite`, 5 phát ngôn kể cả trigger. Quality 5/10,
  intent B (8/10), tổng 6.5/10; judge không phát hiện đảo vai (0/3 lượt khách).
  Đây là điểm của mẫu mô phỏng, không phải điểm chính thức học viên.
- Lần benchmark đầu dừng vì `finish_reason=length`; không có file score thành công.
  Adapter được sửa để dùng `GEMINI_THINKING_HEADROOM` và reasoning effort hiện có;
  lần chạy sau hoàn thành, cả 7 responses có `finish_reason=stop`.
- Auto-review ban đầu chặn gửi payload sang Gemini; chỉ retry sau khi người dùng
  cho phép cụ thể dữ liệu demo/persona/câu sale mẫu tới endpoint Google Gemini.

Bằng chứng: [text và phiên đã lưu](text_session.json),
[dataset](dataset_demo_vi.jsonl), [benchmark](benchmark/salesllm_eval_1790873433.jsonl),
[calls thành công](benchmark_calls.json), [calls lần bị cắt](benchmark_failed_calls.json),
[fingerprint code và cây](manifest.json).

Chạy lại từ root (cần quyền gửi cùng payload demo sang Gemini):

```powershell
$env:PYTHONPATH = 'src;.'
./.venv/Scripts/python.exe -m pytest tests/test_salesllm_integration.py tests/test_scenario_runtime.py tests/test_scenario_graph.py tests/test_scenario_api.py tests/test_scenario_llm_client.py tests/test_scenario_build.py -q
./.venv/Scripts/ruff.exe check src tests eval/salesllm eval/results/pr15_stabilization
./.venv/Scripts/python.exe eval/results/pr15_stabilization/run_smoke.py
./.venv/Scripts/python.exe eval/results/pr15_stabilization/run_benchmark_smoke.py --dataset eval/results/pr15_stabilization/dataset_demo_vi.jsonl --provider gemini --assistant_model gemini-3.5-flash-lite --user_model gemini-3.5-flash-lite --language vi --max_samples 1 --max_rounds 2 --output_dir eval/results/pr15_stabilization/benchmark
```

Các script dùng client thật, chỉ giới hạn timeout/retry và ghi usage. Phiên text
giới hạn 2 lượt để kiểm tra lifecycle; benchmark giới hạn 2 vòng, không chứng minh
đã chốt sale hay đo được chất lượng model trên nhiều tình huống. Chưa chạy lại
extract/build cây mới bằng model thật, browser/voice, DB hoặc pipeline điểm 4 trục.
Natural termination/chống đảo vai của coach còn là regex, có thể nhầm lời trích dẫn
của khách. Không thêm tính năng trainee, schema hoặc dependency trong task này.
