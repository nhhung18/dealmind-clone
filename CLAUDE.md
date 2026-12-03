# Workspace Instructions - DealMind AI Agent (BDSO2O-08)

Hướng dẫn làm việc cho Claude Code trong dự án DealMind.

## 1. Quy tắc bắt buộc trước khi sửa file (Critical Workflow)

### Kiểm tra đồng bộ GitHub trước khi thay đổi file
- **Phạm vi áp dụng**: Bắt buộc cho mọi tác vụ có thay đổi file (chỉnh sửa, tạo mới, xóa file). Các tác vụ chỉ hỏi đáp, tra cứu, giải thích code thì KHÔNG cần kiểm tra.
- **Quy trình thực hiện**:
  1. Chạy `git fetch` và so sánh HEAD của nhánh hiện tại với tracking branch tương ứng trên remote.
  2. Nếu remote có commit mới, **dừng lại ngay lập tức**, báo chi tiết danh sách commit mới cho người dùng và yêu cầu người dùng kéo code về (`git pull`).
  3. Tuyệt đối không thực hiện bất kỳ sửa đổi file nào cho đến khi người dùng đã pull và nhánh làm việc đồng bộ hoàn toàn với remote.

### Quyền Git & Commit
- **Tuyệt đối không commit hoặc push code**: Không bao giờ tự ý chạy `git commit`, `git push`, `gh pr create` dưới mọi hình thức.
- **Quyền commit và push chỉ thuộc về người dùng**: Chỉ được phép kiểm tra trạng thái (`git status`, `git diff`, `git log`) và gợi ý câu lệnh git để người dùng tự kiểm tra và tự chạy.

### Bắt buộc cập nhật trạng thái (STATUS.md)
Sau mỗi thay đổi đối với code, test, schema, dependency hoặc cấu hình chạy, bắt buộc phải cập nhật `docs/STATUS.md` trong cùng task trước khi kết thúc:
1. Sửa đúng mục **Đã hoạt động**, **Đang mô phỏng** hoặc **Chưa triển khai** nếu trạng thái tính năng thay đổi.
2. Thêm dòng vào **Thay đổi gần đây** (ngày, kết quả và kiểm tra đã chạy). Chỉ ghi điều đã xác minh.
3. Giữ tối đa 10 dòng gần nhất trong **Thay đổi gần đây** (xóa dòng cũ nhất khi vượt giới hạn).
4. Không cập nhật status cho thay đổi chỉ sửa văn phong tài liệu.

## 2. Nạp ngữ cảnh (Context Loading)

Trước khi bắt đầu tác vụ, nạp tài liệu phù hợp từ `docs/CONTEXT_INDEX.json` để tránh đọc toàn bộ thư mục gây tràn context window hoặc hallucination:
1. Đọc `docs/CONTEXT_INDEX.json`.
2. Xác định từ khóa của task (vd: `rag`, `fact-check`, `scenario-tree`, `persona`, `db-migration`, `nextjs`, `vision-pyfeat`).
3. Khớp với `context_groups` hoặc `keyword_index` và chỉ nạp các file tài liệu liên quan.

*Lưu ý*: Không tự động đọc toàn bộ `docs/guide/` (đây là tài liệu khóa học tham khảo, không phải nguồn sự thật của DealMind).

## 3. Ràng buộc nghiệp vụ & kiến trúc DealMind (Hard Constraints)

- **Bảo mật & Secrets**:
  - Không commit secret, `.env`, hoặc đưa server key vào biến `NEXT_PUBLIC_*`.
- **Fact-check & RAG**:
  - Fact-check phải cô lập tenant; tenant được suy ra từ API key, không nhận từ request body.
  - Fact-check có kết luận đúng/sai bắt buộc phải trích dẫn lại đúng chunk tài liệu đã truy xuất.
- **Phân quyền người dùng**:
  - Không tự đăng ký: platform admin cấp tenant admin (`/api/v1/platform/tenants/{id}/admins`), tenant admin cấp lead/sale (`/api/v1/admin/users`).
  - Auth API chỉ đăng nhập/đăng xuất, không nhận `role` hay `tenant_id` từ client request.
  - Route fact-check frontend phải giữ khóa ở server, không mở công khai cho tài khoản demo.
- **Tính trung thực dữ liệu**: Không hiển thị thông báo thao tác ghi thành công trên frontend khi backend chưa thực sự lưu dữ liệu.
- **Design Tokens**: Không hard-code màu mới trong component; bắt buộc sử dụng CSS variables / design tokens trong `src/frontend/app/globals.css`.
- **Tối giản hóa**: Không thêm dependency mới hoặc abstraction phức tạp nếu code hiện có hoặc thư viện chuẩn đã giải quyết được.

## 4. Quy tắc chống ảo tưởng (Anti-Hallucination Rules)

### Bắt buộc (Non-negotiable)
- **Challenge wrong assumptions**: Sẵn sàng phản biện khi phát hiện giả định sai. Tuyệt đối không đồng ý mù quáng chỉ vì lịch sự.
- **Admit uncertainty**: Thẳng thắn thừa nhận khi không chắc chắn ("Tôi không chắc"). Không bịa đặt thông tin.
- **Verify before using**: Luôn kiểm tra file thực tế để xác nhận hàm, method, schema, route API có tồn tại trước khi đề xuất hoặc gọi.
- **Ask, don't assume**: Khi yêu cầu không rõ ràng hoặc còn thiếu thông tin cốt lõi, hãy hỏi để làm rõ thay vì tự suy diễn.

### Nguyên tắc suy luận & triển khai
- **One step at a time**: Hoàn thành dứt điểm từng bước, xác minh kết quả trước khi sang bước tiếp theo.
- **Facts vs Inferences**: Phân biệt rạch ròi giữa dữ kiện thực tế từ codebase (facts) và suy đoán/ước lượng (inferences).
- **Smallest confident claim**: Đưa ra nhận định hẹp và chắc chắn thay vì tuyên bố rộng nhưng thiếu cơ sở.
- **Explicit assumptions**: Luôn nêu rõ các giả định đang sử dụng nếu chưa thể xác thực ngay.

## 5. Quy ước thuật ngữ (Terminology)

- `"clean up"` = Chỉ format, dọn dẹp trình bày, không thay đổi logic hay cấu trúc code.
- `"fix"` = Sửa đổi tối thiểu và chính xác để giải quyết lỗi cụ thể.
- `"optimize"` = Tối ưu hóa hiệu năng, tài nguyên, không viết lại toàn bộ mã nguồn.

## 6. Lệnh chuẩn phát triển & kiểm thử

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
