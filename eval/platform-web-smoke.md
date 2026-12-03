# Kiểm thử web tenant → platform — 2026-10-11

Baseline code: `4b74b72` cùng thay đổi chưa commit; nhánh `feat/add-lack-apis-admin-platform`.
Đã fetch origin trước thay đổi tài liệu: nhánh không có upstream/remote cùng tên;
HEAD và `origin/dev` không lệch commit (0/0). Không sửa implementation trong lần smoke này.

Dùng Chrome localhost, đăng nhập sale demo qua giao diện; công ty DEMO, dự án
AN_PHUC_RIVERSIDE, kịch bản “[Demo luyện text] Khách đầu tư hỏi chiết khấu”.
Tạo phiên #3574, gửi hai câu kiểm thử tổng hợp, nghe TTS và kết thúc phiên qua UI.
Sau đó đăng nhập lại admin platform để đọc báo cáo. Dữ liệu được giữ lại theo yêu cầu.

## Kết quả đã đối chiếu UI và DB

| Dịch vụ | Lượt | Chưa định giá |
| --- | ---: | ---: |
| customer | 3 | 3 |
| tts | 3 | 0 |
| fact_check (gồm classification) | 3 | 3 |
| embedding | 1 | 0 |
| grader | 1 | 1 |
| Tổng | 11 | 7 |

- Không có lỗi hoặc lượt đang chạy trong 11 usage events; p95 6304 ms.
- TTS USD 0.00852000, embedding USD 0.00000232; tổng phần đã định giá USD 0.00852232.
  Bảy lượt LLM dùng model cấu hình `gpt-6-luna` chưa khớp bảng giá. Không suy giá hoặc coi miễn phí.
- Báo cáo trainee `/trainee/bao-cao?session=3574`: điểm tạm 42/100, không phê duyệt final.
- Job scoring `8ba2a6b8-f574-4b08-b8bf-d5c3bfd5c85a`: succeeded, lần chạy 1.
- Avatar DH_live `ed712278-8388-4029-a587-ea38cb4cab35`: ended, quan sát heartbeat 60 giây;
  đây không phải thời gian tính phí.
- Request kết thúc/chấm điểm `5d974727-6fee-49c1-b5d4-9a5141a7e380`: UI tra cứu
  liên kết 5 usage events, 1 job, 4 audit events; cùng tenant/actor/session.
- Trace evaluation `01a12b9d-295d-7f91-a26c-806c9b60d497`: thành công, 14.40 giây,
  11 bước; metadata có DEMO, session 3574, request/job đúng. UI không hiển thị nội dung hội thoại.
- Dashboard, `/admin/su-dung`, `/admin/van-hanh` và `/admin/ai-tracing` hiển thị dữ liệu thật.

## Bằng chứng

Ảnh usage, job/avatar, trace và báo cáo của lượt smoke này không còn trong repo.
Các kết quả bên trên là ghi chép của ngày 11/10; không coi là có ảnh đính kèm.

Bằng chứng hiện có để nộp: [AI Logs](AI_LOGS.md),
[bản xuất metadata Langfuse ngày 18/10](results/langfuse_demo_metadata_20261018.json)
và [chứng từ chat/voice API thật ngày 14/10](results/release_paid_smoke_20261014.json).
Đây là các lượt khác, không phải ảnh hay trace khôi phục của phiên #3574.

## Giới hạn

Chưa thử STT, tạo scenario, index tài liệu, tải đồng thời hoặc production trong lượt này.
Không gửi broadcast, retry job lỗi cũ, purge dữ liệu khách hoặc sửa bảng giá.
Hai lần đọc chi tiết LangSmith trả HTTP 503 tạm thời; tải lại thành công. “0 lỗi” ở trên
chỉ nói về 11 usage AI, không phải mọi HTTP request. Health ElevenLabs HTTP401 từ trước
vẫn cần kiểm key/quyền nếu sử dụng; smoke này dùng OpenAI TTS.

Không chạy lại suite tự động vì lần này chỉ tạo dữ liệu thử và cập nhật bằng chứng.
Kết quả suite implementation trước đó nằm trong `platform-*-final.txt`.
