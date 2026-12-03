# Hoàn thiện MVP DealMind — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện 4 deliverable MVP: Architecture diagram (rendered), ≥10 PR merged, README hoàn chỉnh, và ≥5 eval evidence với output thực tế.

**Architecture:** Dự án đã có nền tảng vững — 13 PR merged, README chi tiết, 12 mermaid diagrams, 22 fact-check test cases. Công việc còn lại là: (1) render architecture diagrams thành hình ảnh, (2) merge code từ dev vào main qua PR mới, (3) polish README, (4) chạy eval thực tế và ghi lại output.

**Tech Stack:** Mermaid CLI (mmdc) cho render diagrams, GitHub CLI cho PR, pytest/rag_cli cho eval.

**Spec:** Yêu cầu MVP từ BTC khóa học AI in Action.

## Global Constraints

- Branch `main` là branch nộp bài — mọi thứ phải merge về main.
- Không commit `.env` hoặc API key.
- Architecture diagrams phải render được (PNG/SVG hoặc HTML viewable).
- Eval evidence phải có output thực tế, không placeholder.

## Review Focus

1. **README thiếu thông tin thành viên** — section "Thành viên" đang trống, reviewer sẽ trừ điểm nếu không điền.
2. **Eval report còn placeholder** — `eval/results/report.md` toàn `⏳` và `[paste output here]`, cần thay bằng số liệu thật.
3. **Dev có 173 commits chưa merge** — nếu merge lỗi hoặc conflict, main có thể bị hỏng.
4. **Architecture diagrams chỉ là mermaid text** — nếu reviewer mở trên GitHub mà mermaid không render, cần có ảnh fallback.
5. **Fact-check eval cần DB + Ollama đang chạy** — nếu infra không sẵn, eval sẽ fail.

---

### Task 1: Render Architecture Diagrams thành hình ảnh

**Files:**
- Source: `docs/architecture_diagram.md` (12 mermaid diagrams)
- Create: `docs/diagrams/01-system-context.png` ... `docs/diagrams/12-deployment.png`
- Modify: `docs/architecture_diagram.md` (thêm link ảnh)

**Interfaces:**
- Consumes: mermaid code blocks trong `docs/architecture_diagram.md`
- Produces: PNG files trong `docs/diagrams/`, link trong markdown

- [ ] **Step 1: Cài mermaid-cli**

```bash
npm install -g @mermaid-js/mermaid-cli
```

- [ ] **Step 2: Tạo thư mục `docs/diagrams/`**

```bash
mkdir -p docs/diagrams
```

- [ ] **Step 3: Extract và render từng mermaid block thành PNG**

Viết script trích xuất 12 code blocks mermaid từ `docs/architecture_diagram.md`, lưu thành `.mmd` tạm, rồi chạy `mmdc -i <file>.mmd -o docs/diagrams/<name>.png -t dark -b transparent`. Đặt tên file theo mục lục đã có (01-system-context, 02-components, ..., 12-deployment).

Nếu mmdc không cài được (cần puppeteer/chromium), dùng phương án thay thế: tạo một file HTML đơn lẻ `docs/architecture_diagram.html` dùng mermaid.js CDN để render tất cả diagrams — file này viewable offline trong browser.

- [ ] **Step 4: Thêm link ảnh vào `architecture_diagram.md`**

Dưới mỗi mermaid code block, thêm dòng `![Tên sơ đồ](diagrams/<name>.png)` để có fallback khi mermaid không render.

- [ ] **Step 5: Verify diagrams render đúng**

Mở file HTML hoặc kiểm tra PNG files có nội dung (filesize > 1KB).

- [ ] **Step 6: Commit**

```bash
git add docs/diagrams/ docs/architecture_diagram.md
git commit -m "docs: render architecture diagrams as images for MVP review"
```

---

### Task 2: Merge dev → main qua PR (đảm bảo ≥10 PR)

**Files:**
- Toàn bộ diff dev..main (173 commits)

**Interfaces:**
- Consumes: branch `dev` với 173 commits ahead of main
- Produces: PR merged vào main, tổng PR ≥ 14 (13 cũ + ≥1 mới)

> **Lưu ý:** Repo đã có 13 merged PRs (#1–#20), đã vượt yêu cầu ≥10. Task này merge code mới nhất từ dev về main để deliverable nộp bài đầy đủ.

- [ ] **Step 1: Kiểm tra trạng thái dev vs main**

```bash
git log --oneline main..dev | wc -l
git diff --stat main..dev | tail -5
```

- [ ] **Step 2: Push dev lên remote**

```bash
git push origin dev
```

- [ ] **Step 3: Tạo PR từ dev → main**

```bash
gh pr create --base main --head dev \
  --title "feat: merge all dev work for MVP submission" \
  --body "Merge 173 commits from dev including:
- UI redesign (lead, trainee, admin panels)
- Fact-check API integration with OpenAI
- Per-turn scoring and session review
- Lead approval workflow
- Admin-provisioned accounts
- Personnel and document management"
```

- [ ] **Step 4: Merge PR**

```bash
gh pr merge --merge
```

Nếu `gh` không có, merge local:

```bash
git checkout main
git merge dev --no-ff -m "Merge branch 'dev' into main for MVP submission"
git push origin main
```

- [ ] **Step 5: Verify merge thành công**

```bash
git log --oneline main | head -5
```

---

### Task 3: Hoàn thiện README.md

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: README hiện tại (đã có setup, env vars, sample queries)
- Produces: README hoàn chỉnh với thông tin thành viên, sample queries rõ ràng hơn

- [ ] **Step 1: Điền thông tin thành viên**

Thay section "Thành viên" placeholder bằng thông tin thật của đội. Hỏi user nếu chưa biết.

- [ ] **Step 2: Đảm bảo section Sample Queries rõ ràng**

Kiểm tra README đã có sample queries cho:
- Fact-check search: `rag_cli search "chiết khấu thanh toán sớm 95%"` — đã có ✓
- Fact-check eval: `rag_cli eval mock-documents/fact_check_cases.json` — đã có ✓

Nếu thiếu, thêm 1–2 ví dụ gọi API trực tiếp qua curl.

- [ ] **Step 3: Verify README renders đúng trên GitHub**

Kiểm tra bảng, code blocks, links không bị vỡ bằng cách đọc lại file.

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: complete README with team info and sample queries"
```

---

### Task 4: Tạo Eval Evidence — ≥5 manual test cases với output thực tế

**Files:**
- Modify: `eval/results/report.md` (thay placeholder bằng kết quả thật)
- Create: `eval/results/manual_test_cases.md` (5+ test cases với input/output)

**Interfaces:**
- Consumes: `mock-documents/fact_check_cases.json` (22 test cases), running backend + DB
- Produces: `eval/results/manual_test_cases.md` với ≥5 test cases documented

- [ ] **Step 1: Xác định 5 test cases đại diện**

Chọn từ `fact_check_cases.json` 5 cases cover các verdict khác nhau:
1. Claim đúng (CORRECT) — căn hộ B-09.03 giá 1.512 triệu
2. Claim đúng (CORRECT) — chiết khấu mua sỉ 1.0%
3. Claim sai (INCORRECT) — chiết khấu 10% thay vì 8%
4. Claim sai (INCORRECT) — ân hạn nợ gốc 24 tháng
5. Claim đúng (CORRECT) — quy định không cộng dồn ưu đãi

- [ ] **Step 2: Chạy eval thực tế nếu infra sẵn sàng**

```bash
PYTHONPATH=src python -m backend.rag_cli eval mock-documents/fact_check_cases.json --tenant-id DEMO
```

Ghi lại output console. Nếu infra không sẵn sàng, dùng kết quả từ các file JSON đã có trong `eval/results/`.

- [ ] **Step 3: Tạo `eval/results/manual_test_cases.md`**

Tạo file với format cho mỗi test case:

```markdown
## Test Case N: [Mô tả ngắn]

**Input (claim):** [câu claim]
**Expected verdict:** [CORRECT/INCORRECT]
**Actual verdict:** [CORRECT/INCORRECT]
**Evidence document:** [document ID]
**Evidence quote:** [trích dẫn]
**Result:** ✅ PASS / ❌ FAIL
**Screenshot/Output:** [paste actual API response hoặc CLI output]
```

- [ ] **Step 4: Cập nhật `eval/results/report.md`**

Thay các placeholder `⏳` và `[paste output here]` bằng:
- Số liệu thật từ eval run (hoặc từ các JSON files đã có)
- Link tới `manual_test_cases.md`
- Kết quả pytest thật

- [ ] **Step 5: Chạy pytest và ghi output**

```bash
PYTHONPATH=src python -m pytest tests/ -v --tb=short 2>&1 | head -80
```

Paste output vào report.

- [ ] **Step 6: Commit**

```bash
git add eval/results/manual_test_cases.md eval/results/report.md
git commit -m "eval: add 5 manual test cases with actual output for MVP review"
```

---

### Task 5: Final merge và verify

**Files:**
- Tất cả thay đổi từ Task 1–4

**Interfaces:**
- Consumes: Commits từ Task 1–4
- Produces: Branch `main` sẵn sàng nộp bài

- [ ] **Step 1: Merge tất cả thay đổi vào main**

Nếu làm trên branch riêng:
```bash
git checkout main
git merge <branch> --no-ff
git push origin main
```

- [ ] **Step 2: Verify checklist MVP**

| Yêu cầu | Kiểm tra | Đạt? |
|---|---|---|
| Architecture diagram | `docs/diagrams/` có ≥1 rendered diagram HOẶC `docs/architecture_diagram.html` viewable | |
| ≥10 PR merged | `git log --all --grep="Merge pull request" \| wc -l` ≥ 10 | |
| README.md | Section Thành viên có tên, env vars listed, sample queries có | |
| ≥5 eval test cases | `eval/results/manual_test_cases.md` có ≥5 cases với actual output | |

- [ ] **Step 3: Commit final nếu có thay đổi nhỏ**

```bash
git add -A
git commit -m "chore: final MVP verification and cleanup"
git push origin main
```
