# Workspace Instructions - DealMind AI Agent (BDSO2O-08)

Hướng dẫn làm việc cho Claude Code trong dự án DealMind — Nền tảng AI Sales Coaching & Role-play đa doanh nghiệp.

## 1. Hệ thống Quy tắc Modular (`.claude/rules/`)

Dự án áp dụng hệ thống quy tắc modular. AI bắt buộc phải đọc và tuân thủ các quy tắc chi tiết theo từng module:

- [`.claude/rules/git-workflow.md`](.claude/rules/git-workflow.md): **Quy trình Git**
  - Bắt buộc kiểm tra `git fetch` và so sánh remote trước khi sửa file (yêu cầu pull nếu có commit mới).
  - Tuyệt đối không commit hoặc push code (`git commit`, `git push`). Quyền này chỉ thuộc về người dùng.
- [`.claude/rules/jira-workflow.md`](.claude/rules/jira-workflow.md): **Quy trình Quản lý Task & Đồng bộ Jira MCP**
  - Mọi task kỹ thuật bắt buộc gắn với Jira Issue Key hợp lệ; cấm âm thầm bỏ qua quy trình ("Zero Silent Bypass").
  - Pha 1 (DoR): Đọc Scope, AC qua `jira_get_issue`, chuyển "In Progress"; chỉ comment khi cần hỏi làm rõ yêu cầu.
  - Pha 2 (DoD): Sau khi đạt 100% kiểm thử (Ruff, Pytest, Typecheck), chuyển "In Review" (tuyệt đối KHÔNG tự chuyển Done, để dev tự chuyển tay sau khi merge code); chỉ comment khi có lưu ý kỹ thuật quan trọng cho Reviewer/QA.
  - Bắt buộc dừng lại hỏi người dùng khi thiếu Issue Key hoặc gặp lỗi xác thực/kết nối MCP (401, 404).
- [`.claude/rules/hard-constraints.md`](.claude/rules/hard-constraints.md): **Ràng buộc bất biến kiến trúc & nghiệp vụ**
  - Bảo mật: Không commit secret, `.env`, không đưa khóa vào `NEXT_PUBLIC_*`.
  - Fact-check & RAG: Cô lập tenant (API key server, không nhận từ client body); trích dẫn đúng chunk tài liệu đã truy xuất.
  - Phân quyền: Không tự đăng ký (Platform Admin -> Tenant Admin -> Lead/Sale); auth API không nhận role/tenant_id từ client.
  - Trung thực: Không báo ghi thành công khi backend chưa lưu.
  - Design tokens: Dùng CSS variables từ `src/frontend/app/globals.css`, không hardcode màu.
  - Quy tắc chống ảo tưởng (Anti-Hallucination): Challenge wrong assumptions, admit uncertainty, verify before using, ask don't assume.
- [`.claude/rules/backend.md`](.claude/rules/backend.md): **Tiêu chuẩn Backend (FastAPI, Alembic, PostgreSQL/pgvector, Pytest)**
  - Code-first Alembic migrations, đồng bộ `docs/architecture/db-tables.md`, Ruff linting 100% clean.
- [`.claude/rules/frontend.md`](.claude/rules/frontend.md): **Tiêu chuẩn Frontend (Next.js 15, React 19, TypeScript, Tailwind)**
  - Phân tách rõ Server/Client component, strict typecheck, sử dụng design tokens.

## 2. Nạp ngữ cảnh (Context Loading)

Trước khi bắt đầu tác vụ, nạp tài liệu phù hợp từ `docs/CONTEXT_INDEX.json` để tránh đọc toàn bộ thư mục gây tràn context window hoặc hallucination:
1. Đọc `docs/CONTEXT_INDEX.json`.
2. Xác định từ khóa của task (vd: `rag`, `fact-check`, `scenario-tree`, `persona`, `db-migration`, `nextjs`, `vision-mediapipe`).
3. Khớp với `context_groups` hoặc `keyword_index` và chỉ nạp các file tài liệu liên quan.
4. Nguồn điều hướng tổng quan danh mục tài liệu: `docs/README.md`.

## 3. Quy ước thuật ngữ (Terminology)

- `"clean up"` = Chỉ format, dọn dẹp trình bày, không thay đổi logic hay cấu trúc code.
- `"fix"` = Sửa đổi tối thiểu và chính xác để giải quyết lỗi cụ thể.
- `"optimize"` = Tối ưu hóa hiệu năng, tài nguyên, không viết lại toàn bộ mã nguồn.

## 4. Lệnh chuẩn phát triển & kiểm thử

- **Chạy toàn hệ thống (Windows / Git Bash)**:
  `./dev.sh`
- **Backend Tests & Linting**:
  `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest`
  `ruff check src tests`
- **Database Migrations & Validation**:
  `./.venv/Scripts/python.exe -m alembic upgrade head`
  `./.venv/Scripts/python.exe -m alembic check`
- **Frontend Typecheck & Build**:
  `cd src/frontend && npm run typecheck -- --incremental false`
  `npm run build`
