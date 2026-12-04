# Kiểm chứng hoàn thiện dự án — 2026-10-14

Baseline: commit `dc8a45f9c11ed93d7323cf98a762e789dc01cf34`, hiện ở nhánh
`feat/wire-all-feature`. Commit `origin/main` `20da86a` có cùng nội dung với baseline.
Fetch tiếp phát hiện `origin/dev` thêm `a18ad55` (test cache-write và STATUS);
người dùng yêu cầu tiếp tục checkout hiện tại, không pull. Các sửa đổi ở working tree, chưa commit,
push hoặc deploy. Codex tự triển khai và kiểm tra theo lựa chọn người dùng;
không dùng Anti và chưa có review độc lập từ một người/agent khác.

## Kết luận

**Đã xử lý các vấn đề được ghi nhận trong phạm vi sửa local và chạy các kiểm tra bên dưới.**
Theo xác nhận mới nhất của chủ dự án, đợt này chỉ hoàn thiện dự án, chưa release.
Tài khoản, mật khẩu, phiên đăng nhập và cấu hình Stripe production giữ nguyên;
không thực hiện thêm thay đổi Stripe, commit/push hoặc triển khai trong đợt này.
Các sửa billing đã thực hiện trước xác nhận này được giữ trong working tree.

Các quan sát production dưới đây ghi nhận thời điểm kiểm tra trước khi chốt lại
phạm vi, không phải danh sách công việc triển khai đang chờ phê duyệt.
Production được người dùng xác nhận là <https://dealmind.nvtai24.cloud/>.
`/api/ping` 200 cho cả frontend/backend `97ba24769619a497037eea3f93d1ff3973a670b4`,
nhưng `/api/ready` và POST webhook không chữ ký đều trả 404. Máy chủ chưa có bản sửa.
[Workflow mới nhất](https://github.com/AI20K-Build-Phase-Cohort-4/P-048/actions/runs/38503801288)
bị chặn ở test cache-write; bản sửa local đã vượt qua test này.
Có 9 tài khoản seed đang hoạt động với mật khẩu mặc định (8 trainee, 1 lead).
Stripe đang ở test mode, có cấu hình khóa/secret, chưa có endpoint khớp domain
trong lần kiểm tra. Không thay đổi tài khoản hoặc cấu hình này theo yêu cầu chủ dự án.
Guard từ chối mật khẩu seed trong môi trường production hiện chỉ nằm ở code local,
chưa áp dụng lên bản production đang chạy.

Đã kiểm tra VM qua IAP/khóa hiện có: APP_ENV=production, revision `4ecd8cf93fd3`,
backend/DB/MinIO healthy, còn khoảng 71 GiB đĩa. Phát hiện dump ngày 13/10 là 0 byte;
đã tạo bộ backup DB/MinIO/backend_data mới bằng script có validation, kiểm tra phục
hồi DB và 8 migration trên bản sao riêng. Không cập nhật DB ứng dụng.

API thật local với dữ liệu tổng hợp đã chạy chat và voice, không mở thiết bị của
người dùng. Ngân sách được chốt 2 USD; 10 usage events đều định giá, tổng ước tính
0,01389381 USD. Không coi đây là chi phí đã đối soát hóa đơn provider hoặc nghiệm
thu micro/camera thật. Người dùng chưa đặt mục tiêu tải/SLA; không suy SLA từ hai phiên.

## Đối soát luồng giữa các vai trò

| Luồng | Phía người dùng | Phía quản trị | Trạng thái sau sửa và bằng chứng |
| --- | --- | --- | --- |
| Đăng ký/nâng cấp/gia hạn | Admin công ty mở Checkout/Portal; Lead chỉ xem | Hóa đơn và gói theo snapshot trong lịch sử doanh thu | API và DB đã nối; webhook chỉ cấp quyền sau xác minh. Test billing kiểm lặp, sai thứ tự, hóa đơn cũ, nâng cấp và bảo toàn thuê bao mới. Cấu hình/delivery production giữ nguyên theo yêu cầu. |
| Hoàn tiền/tranh chấp | Giữ quyền sử dụng theo quyết định chủ sản phẩm | Số tiền hoàn, trạng thái tranh chấp và cảnh báo đối soát | Đã nối charge → Invoice Payments → invoice, đọc trạng thái canonical, lưu audit. Không cộng test vào tiền thật. Chưa tạo refund/dispute thật. |
| Nhân sự | Admin công ty cấp/sửa tài khoản bằng API thật | Lead xem nhân sự và giao bài cho đúng người | Bỏ CRUD chỉ sửa state tại PeopleView; nút Giao bài mang ID nhân sự sang luồng hiện có. Chrome xác minh danh sách backend. |
| Giao bài → luyện → thẩm định | Trainee luyện và nhận báo cáo/chứng nhận | Lead giao bài, duyệt phiên và chỉnh điểm có lý do | Backend regression kiểm quyền, rubric, assignment, scoring và certification; hai phiên chat/voice API thật trả báo cáo sale/Lead. Chưa nghiệm thu chất lượng chấm trên tập hội thoại lớn. |
| Camera → báo cáo | Trainee đồng ý hình ảnh riêng, tùy chọn | Lead đọc tóm tắt trên lượt sale đã lưu | Đã lưu DB; kiểm chủ phiên/tenant/lượt/consent trước provider. Test API gửi multipart → lưu → Lead đọc; điểm rubric giữ nguyên. Không lưu video gốc. |
| Audio → nghe lại | Trainee đồng ý xử lý/lưu audio trước khi gọi | Lead nghe bản ghi trong nhóm | Backend từ chối lưu nếu chưa có consent. Chứng từ consent theo phiên gồm version, người đồng ý và thời gian server. Cần test thiết bị thật. |
| Tài liệu → RAG/usage | Company Admin quản lý tài liệu, trainee/Lead đọc theo quyền | Platform xem usage và giới hạn | Giữ các API thật; regression kiểm namespace tenant, truy cập tài liệu, quota và fact-check có chunk dẫn chứng. OCR PDF scan vẫn ngoài phạm vi hiện có. |
| Giữ/xóa dữ liệu | Công ty mới mặc định audio 30 ngày, phiên/báo cáo 365 ngày | Chính sách riêng và null/unlimited hiện hữu được giữ | Hai migration chỉ thêm cột/default; maintenance mỗi giờ chỉ bật qua profile sau khi chấp nhận preview. Công ty chưa đủ điều kiện purge không chặn công ty khác. Không chạy xóa dữ liệu ứng dụng. |
| Điểm nghẽn của đội | Đã gỡ khỏi menu và đường dẫn chức năng | Không bổ sung phân loại phản đối hoặc báo cáo này | Gỡ theo yêu cầu người dùng; Chrome xác minh menu vắng và URL cũ trả trang không tìm thấy. |

Nguồn sửa chính: [billing.py](../src/backend/services/billing.py),
[billing_ledger.py](../src/backend/services/billing_ledger.py),
[platform_revenue.py](../src/backend/services/platform_revenue.py),
[media.py](../src/backend/services/media.py),
[CallRoom.tsx](../src/frontend/components/app/trainee/CallRoom.tsx),
[PeopleView.tsx](../src/frontend/components/app/lead/PeopleView.tsx).

## Giao diện và xử lý lỗi

- Thay mã màu trực tiếp trong component bằng design token; thay chữ nhỏ dưới
  11px bằng 12px, gồm tick của biểu đồ doanh thu. Giữ font và container hiện có.
- Xóa modal/thao tác nhân sự không có backend lưu. Empty state phân biệt nhóm
  chưa có thành viên với bộ lọc không tìm được ai.
- `pageGet` phân biệt 401/403/404/lỗi server/JSON không hợp lệ. 401 đi qua route
  xóa cookie để tránh vòng lặp đăng nhập; lỗi tiến độ không hiển thị như hết dữ liệu.
- Sửa breadcrumb dự án theo vai trò. Camera chỉ gửi sau khi lượt sale đã lưu;
  retry lời sale không gửi vision cho lượt chưa tồn tại. Kết quả muộn vẫn hiện
  trong phiên đã kết thúc, không đi vào cuộc gọi mới.
- Chrome kiểm màn Lead desktop và viewport 390×844; viewport đã khôi phục.
  Đây không phải nghiệm thu thủ công toàn bộ màn hình của cả bốn vai trò.

## Bằng chứng kiểm chứng

| Kiểm tra | Kết quả |
| --- | --- |
| Backend toàn bộ `pytest -p no:cacheprovider -q --tb=short` | Bản cuối 801 đạt, 1 bỏ qua vision E2E, 0 lỗi. |
| Bộ backend liên quan sau guard cuối | 65 đạt: billing, maintenance, consent/vision service, migration round-trip và readiness. |
| API vision persistence | 1 đạt: từ chối thiếu consent/không đúng quyền/lượt khách trước provider, lưu kết quả, Lead đọc lại, không đổi điểm. |
| Frontend `node --experimental-test-isolation=none --test tests/*.mjs` | 172 đạt, 0 lỗi. Bao gồm audio đồng ý riêng, vision gắn ID lượt thật/retry, báo cáo và cookie/readiness. |
| `npm run typecheck -- --incremental false` / `npm run build` | Đạt; build production sinh 56/56 trang sau khi bỏ mục đội. Cache type cũ của trang đã xóa đã được dọn. |
| `ruff check src tests` | Đạt sau khi sắp xếp import của các test mới. |
| `alembic check` | Không có migration mới cần sinh; local head `f4b216c08a35`. |
| Hai migration mới | Upgrade → downgrade → upgrade trong schema riêng rollback; giữ retention cũ/null, default 30/365, ràng buộc hoàn tiền 0…amount. Không downgrade DB ứng dụng. |
| Caddy validate | Đạt với cấu hình thật và domain/hash giả trong container tạm. Không mở cổng ứng dụng. |
| Compose `config --quiet` / `config --services` | Đạt với bản sao và env giả ở cả cấu hình mặc định và profile maintenance. Xác nhận mặc định không có service maintenance; chỉ xuất hiện khi bật profile rõ ràng. Không chạy maintenance hoặc stack; đã dọn cấu hình tạm. |
| `next start` ở chế độ production trên local | Khóa cookie rỗng bị từ chối; khóa ngẫu nhiên hợp lệ trả `/api/ready` 200 với DB/MinIO local thật. Tiến trình kiểm tra đã dừng. |
| Browser | Danh sách nhân sự thật, bỏ CRUD giả, mục đội đã gỡ và URL cũ 404. Giao bài mở đúng nhân sự chọn sẵn; đã đóng bản nháp, không gửi. Không nhận đồng ý thay người dùng, không mở thiết bị hoặc gửi dữ liệu khuôn mặt. |
| Script backup/deploy | 5 test backup đạt (thành công, dump lỗi, rỗng, không restore được, nén lỗi), Bash syntax/Ruff đạt. Chỉ rename file đã kiểm chứng; mutex, file mới 0600, giữ 5 bộ. Deploy bắt buộc backup trước đổi TAG/migration nếu đã có DB. Cron mới dùng cùng helper và lưu lỗi vào log. Chưa cài cron mới trên production. |
| Backup production thật | Bộ `*-20261014-050223-97ba247-1794916.*`: DB khoảng 465 KiB, MinIO 426 KiB, backend_data 365 B; pg_restore --list/tar đọc được. Ba file mới chỉ root đọc/ghi; backup cũ được giữ. |
| Diễn tập dữ liệu production | Phục hồi dump vào DB QA tạm, upgrade 8 revision từ 4ecd8cf93fd3 → f4b216c08a35, Alembic check sạch. Giữ hash thuê bao đã ký, chính sách retention và số dòng các bảng dữ liệu chính. DB QA/source tạm đã dọn, DB production giữ revision cũ. |
| API thật | Hai phiên chat/voice local đạt: mở phiên → trả lời → chấm → báo cáo sale/Lead; TTS → ElevenLabs ASR → lưu MinIO → Lead nghe đúng audio. 10 usage events, không lỗi/chưa định giá; 0,01389381 USD ước tính. Schema và audio tổng hợp test đã dọn. |

Receipt: [API thật](../eval/results/release_paid_smoke_20261014.json),
[phục hồi/migration](../eval/results/release_migration_rehearsal_20261014.json).
Lượt khách đáp đo được 1.451/1.591 ms; ASR 2.656 ms, TTS 2.302 ms; hậu kiểm/chấm
4.621/3.094 ms. Đây là mẫu nhỏ local, không phải p95 hoặc SLA của VM production.

Test vision E2E bị bỏ qua yêu cầu môi trường/provider riêng; các test persistence
dùng analyzer giả để kiểm quyền và lưu DB. Hai warning còn lại của Silero/Torch
là deprecation trong dependency, không phải test lỗi.

## Giới hạn kiểm chứng và phạm vi đã chốt

| Hạng mục | Trạng thái |
| --- | --- |
| Production, tài khoản và Stripe | Giữ nguyên theo yêu cầu chủ dự án; không release và không có yêu cầu phê duyệt triển khai đang chờ. Bản local chưa chạy trên máy chủ. |
| Micro/camera và chất lượng chấm | Đã kiểm consent/quyền/persistence bằng test và voice bằng API thật với audio tổng hợp. Chưa nghiệm thu thiết bị người dùng, provider vision E2E hoặc chất lượng chấm trên tập hội thoại lớn. Vision không tham gia rubric. |
| Backup và bảo trì | Backup/restore đã kiểm chứng; helper/cron mới chỉ ở source local. Cron production cũ giữ nguyên. Maintenance profile mặc định tắt; không chạy xóa dữ liệu ứng dụng. |
| Giao diện bốn vai trò và tải | Regression API kiểm quyền; browser kiểm các màn Lead đã nêu, chưa kiểm thủ công mọi màn hình hoặc tải đồng thời. Chưa đặt mục tiêu tải/SLA nên không cam kết các chỉ số này. |
| Dependency | Hai cảnh báo deprecation Silero/Torch; chưa nâng dependency trong đợt sửa. |

Các thao tác VM đã thực hiện trước khi thu hẹp phạm vi chỉ gồm tạo/kiểm tra backup
và phục hồi/migration trên bản sao DB tạm đã dọn. Không thu tiền, đổi mật khẩu,
cutover ứng dụng, cài cron mới hoặc xóa dữ liệu ứng dụng hiện hữu.
Kết quả kiểm thử xác nhận phạm vi đã chạy, không phải cam kết phần mềm không còn lỗi.
