# Hồ sơ nộp bài — DealMind / P-048

Cập nhật **18/10/2026**. Mã đề tài `BDSO2O-08`.
Tổng hợp từ checkout `dev` tại `7c9993489f829eb6b7c12dcd7279ebf87c2dff06`
và các tài liệu/bằng chứng bổ sung trong đợt hoàn thiện hồ sơ.

## Danh sách deliverable

| # | Deliverable | Tài liệu / bằng chứng | Trạng thái |
|---|---|---|---|
| 1 | Source Code | [GitHub](https://github.com/AI20K-Build-Phase-Cohort-4/P-048), [baseline dev](https://github.com/AI20K-Build-Phase-Cohort-4/P-048/tree/7c9993489f829eb6b7c12dcd7279ebf87c2dff06) | Có source; tài liệu bổ sung cần commit/push cùng nhánh nộp. |
| 2 | README.md | [README](../README.md) | Có mô tả, cách chạy, cấu hình, trạng thái, liên kết hồ sơ và Live URL. |
| 3 | Architecture Diagram | [Mermaid](architecture_diagram.md), [lập luận kiến trúc](ARCHITECTURE.md), [HTML](diagrams/architecture.html) | Có; Mermaid đọc được trên GitHub, HTML tải về mở trình duyệt. |
| 4 | AI Logs | [Hướng dẫn và ảnh màn hình](../eval/AI_LOGS.md), [5 trace đầy đủ](../eval/TRACE_EXAMPLES.md), [metadata lịch sử](../eval/results/langfuse_demo_metadata_20261018.json) | 5 trace demo thật có input/retrieval/LLM/output, JSON offline và ảnh; có thêm ảnh overview/trace production lịch sử. |
| 5 | Live URL | [Website](https://dealmind.nvtai24.cloud/), [tài khoản DEMO](../README.md#tai-khoan-demo), [tenant khác](https://docs.google.com/document/d/1HS8TzXhKGnDemRzeO7arFzGn4rklQA72QpWzBAA3rco/edit?tab=t.0), [chứng từ](../eval/results/submission_live_url_20261018.json) | Trang chủ/ping/ready đều 200 ngày 18/10. Tài khoản DEMO ghi trực tiếp trong README; các tenant khác xem Google Docs. |
| 6 | Video Demo | [Video demo cuối trên Google Drive](https://drive.google.com/file/d/1zWIXLOQyioyK6RrsIs7gaOibXcxbn_zm/view?usp=drive_link), [thư mục thuyết trình](../presentation/README.md) | Đã gắn link do nhóm cung cấp. |
| 7 | Pitch Deck | [Slide trên Google Drive](https://drive.google.com/file/d/1EXVKb9n4zzRtxbBkwIHOOZq__lyphCEN/view?usp=drive_link), [thư mục thuyết trình](../presentation/README.md) | Đã gắn link do nhóm cung cấp. |
| 8 | Development Journal | [journal.md](../history/journal.md) | Có nhật ký hồi cứu theo tuần, ghi rõ nguồn và giới hạn. |
| 9 | Worklog / commit history | [Lịch sử commit & tổng hợp](../history/worklog.md) | Có bản tổng hợp và lịch sử reachable từ baseline `dev`. |
| 10 | Evaluation Evidence | [Báo cáo](../../eval/results/report.md), [mục lục](../eval/index.md) | Có dataset, metric, log/JSON/CSV và giới hạn từng lần đo. |

## Cách xem demo

1. Mở [website](https://dealmind.nvtai24.cloud/) và [đăng nhập](https://dealmind.nvtai24.cloud/login).
   Dùng [tài khoản tenant DEMO ghi trực tiếp trong README](../README.md#tai-khoan-demo),
   chọn vai trò muốn trải nghiệm và dùng tài khoản/mật khẩu tương ứng.
   Muốn xem tenant khác, mở [danh sách tài khoản đầy đủ](https://docs.google.com/document/d/1HS8TzXhKGnDemRzeO7arFzGn4rklQA72QpWzBAA3rco/edit?tab=t.0).
   Ứng dụng không có tự đăng ký.
2. Với sale: mở phòng luyện, chọn dự án/kịch bản được giao; dùng chat trước,
   gửi lời sale đúng/sai theo tài liệu, kết thúc phiên và mở báo cáo.
3. Với trưởng nhóm: xem phiên của nhân viên trong nhóm, đọc dẫn chứng và thẩm định.
4. Với quản trị công ty: xem tài liệu, persona và rubric của công ty.
   Với quản trị hệ thống: xem usage/tracing bằng tài khoản có quyền tương ứng.

Các bước 2–4 là lộ trình demo đề xuất theo tính năng trong source, chưa được chạy
lại trên production trong đợt chuẩn bị hồ sơ. Voice cần quyền micro của người dùng
và cấu hình ElevenLabs hợp lệ; chat phù hợp để xem luồng trước khi thử thiết bị.

## Phiên bản và giới hạn

- Kiểm tra HTTP lúc **09:52 UTC+7 ngày 18/10/2026**: frontend/backend cùng revision
  `f3674c159562a8a3ff8913fe1cc8dddb8d5f1bd4`, khác baseline local `7c99934`.
  Không suy ra thay đổi local đã có trên website chỉ từ kết quả health check.
- Bản xuất metadata lúc 09:52 gồm **3 observation của 1 trace DEMO**, không phải
  ba trace độc lập. Bộ bổ sung lúc 17:47 gồm **5 trace / 20 observation**, dữ liệu
  mẫu công khai và lời gọi AI thật ở local/test; có input/output. 4/5 ca khớp
  kỳ vọng, một lỗi phân loại được giữ nguyên. Không suy thành nghiệm thu production.
- Evaluation có số liệu lịch sử/model cũ; đọc cột giới hạn trước khi đưa số lên slide.
- Nhật ký được dựng lại từ chứng từ Git/tài liệu, không phải ghi chép hằng ngày
  tại thời điểm làm việc. Không có số giờ công được xác thực.

## Việc cần chốt trước gửi

- [x] Gắn link [slide](https://drive.google.com/file/d/1EXVKb9n4zzRtxbBkwIHOOZq__lyphCEN/view?usp=drive_link) và [video demo cuối](https://drive.google.com/file/d/1zWIXLOQyioyK6RrsIs7gaOibXcxbn_zm/view?usp=drive_link) do nhóm cung cấp.
- [x] Ghi trực tiếp [tài khoản DEMO](../README.md#tai-khoan-demo) và gắn [link tài khoản tenant khác](https://docs.google.com/document/d/1HS8TzXhKGnDemRzeO7arFzGn4rklQA72QpWzBAA3rco/edit?tab=t.0); tài liệu đọc được không cần đăng nhập Google khi kiểm tra ngày 18/10/2026.
- [ ] Thử đăng nhập/quyền truy cập bằng các tài khoản trong danh sách.
- [ ] Commit/push bộ hồ sơ này, chốt link nhánh hoặc commit cuối để BGK mở đúng bản.
- [x] Có ảnh giao diện Langfuse thật: [tổng quan](../eval/screenshots/langfuse-overview-20261018.jpg)
  và [trace chi tiết](../eval/screenshots/langfuse-trace-detail-20261018.jpg).
- [x] Có [5 trace minh họa đầy đủ](../eval/TRACE_EXAMPLES.md), export được đọc lại
  từ cloud và ghi rõ dữ liệu mẫu, chi phí cùng ca sai nhãn kỳ vọng.
