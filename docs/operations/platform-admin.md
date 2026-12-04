# Vận hành quản trị nền tảng

Các trang `/admin` dùng dữ liệu backend. Chỉ admin hệ thống truy cập được; quản trị
công ty tiếp tục dùng `/cong-ty`. API quản trị không cho sửa điểm của công ty.
Các màn vận hành, kể cả AI Tracing, chỉ trả ID và số liệu kỹ thuật; không trả
prompt, tài liệu, bản chép lời hoặc nội dung hội thoại của khách hàng.

## Chuẩn bị môi trường

1. Cài `requirements.txt`, áp `python -m alembic upgrade head`, chạy `alembic check`.
   Revision `db88ba7940fd` là head hiện tại (49 bảng); ba revision mới bổ sung metadata/receipts/jobs/health/avatar. Không tự áp hạn mức hay ngày hết hạn cho tenant cũ.
2. Đổi mật khẩu các tài khoản seed trước khi đặt `APP_ENV=production`. Production
   từ chối cặp email/mật khẩu demo công khai.
3. Đăng nhập dùng email và mật khẩu; không còn MFA, mã TOTP hoặc mã khôi phục.
   Tài khoản từng bật MFA đăng nhập bằng mật khẩu mà không cần khóa giải mã cũ.
   Các cột MFA cũ được giữ để tránh migration xóa dữ liệu, nhưng không còn được
   sử dụng. `AUTH_MFA_KEY` và `AUTH_REQUIRE_ADMIN_MFA` không còn hiệu lực.
4. Trong **Bảo mật tài khoản**, đổi mật khẩu hoặc thu hồi phiên cá nhân. Đổi/đặt
   lại mật khẩu thu hồi toàn bộ phiên. Tài khoản được yêu cầu đổi mật khẩu chỉ
   vào được khu bảo mật đến khi hoàn tất.
5. Đăng nhập sai năm lần trong 15 phút bị khóa tạm; có thể cấu hình
   `AUTH_LOGIN_MAX_FAILURES`, `AUTH_LOGIN_LOCK_MINUTES`. Khóa tính theo email, không
   thay thế giới hạn lưu lượng ở reverse proxy khi công khai Internet.

## Công ty, gói và tài chính

- Danh sách có tìm kiếm, phân trang, lọc trạng thái, đã hết hạn/sắp hết hạn bảy ngày.
  Hồ sơ lưu liên hệ, ghi chú, lý do thay đổi, ngày bắt đầu/kết thúc, onboarding.
  Ngày tính theo UTC, ngày kết thúc vẫn được sử dụng hết ngày đó.
- Dùng thử phải có ngày kết thúc. Hết hạn/chưa đến ngày bắt đầu không truy cập
  nghiệp vụ được. Tạm ngưng/kết thúc và yêu cầu xóa thu hồi phiên; mở lại cần đăng nhập mới.
- Gói có giá và hạn mức mặc định. Chỉnh gói tác động các công ty đang kế thừa gói;
  dừng cấp mới không tự ngừng công ty hiện hữu. Chọn kế thừa hoặc đặt riêng toàn bộ
  hạn mức. Trống = không giới hạn, 0 = không được sử dụng. Cộng thêm tạm thời chỉ
  cộng vào hạn mức hữu hạn, hết thời hạn thì trở lại mức gốc.
- Hạn mức backend: tài khoản hoạt động, tổng object MinIO (kể cả staging/audio),
  phiên luyện/tháng UTC, số giây STT/tháng, số tác vụ AI đồng thời và ngân sách USD.
  Lưu giữ xóa phiên cũ vẫn bảo toàn số lượt đã dùng trong nhật ký metadata.
- Ghi thanh toán thủ công có mã giao dịch duy nhất trong công ty; VND tính đồng,
  USD tính cent. Sau khi kiểm tra tiền, gia hạn ngày trong hồ sơ/gói. Hệ thống không
  tự thu tiền, phát hành hóa đơn hay xác nhận chuyển khoản.
- Liên kết kích hoạt quản trị công ty dùng một lần, hạn 24 giờ; cấp lại hủy liên kết
  cũ. Sao chép và gửi qua kênh của bạn. Chưa kết nối SMTP hoặc tự gửi email.

## Sử dụng, giá AI và hỗ trợ

- Cấu hình bảng giá theo đúng **dịch vụ, provider, model và đơn vị** ở màn Gói dịch vụ.
  Giá USD/một token, giây, ký tự hoặc request; chuyển giá một triệu token bằng cách
  chia một triệu. Cache token có đơn giá riêng nếu provider trả thông tin cache.
  Giá mới chỉ áp lần gọi mới; lịch sử giữ đơn giá tại thời điểm gọi.
  API từ chối đơn vị không được dịch vụ phát sinh. Preset là mẫu nhập, cần kiểm giá
  hợp đồng/provider trước khi lưu; Gemini TTS có mẫu input/output token riêng,
  không dùng đơn giá ký tự của OpenAI TTS. Ngày 12/10/2026 đã đối chiếu
  [giá Google Standard trả phí](https://ai.google.dev/gemini-api/docs/pricing#gemini-2.5-flash-preview-tts):
  `gemini-2.5-flash-preview-tts` input text USD 0,50/1M token, output audio USD 10/1M token.
  Giá lưu tương ứng là `0.000000500000` và `0.000010000000` USD/token; chỉ áp lần gọi mới.
  Dòng giá ký tự cũ giữ trong lịch sử, runtime Gemini không phát sinh đơn vị này.
- LLM/embedding dùng lượng provider trả về; STT đo thời lượng audio gửi; OpenAI TTS
  tính ký tự, Gemini TTS dùng token. Avatar DH_live chạy local, chỉ ghi vòng đời và
  thời gian quan sát heartbeat, không tạo chi phí provider. Simli đã gỡ khỏi runtime/cấu hình/dependency. Đây là chi phí **ước tính**, không phải hóa đơn provider.
- Telemetry bắt đầu từ phiên bản này, không tự suy giá các lần gọi cũ. Không có đơn
  giá hoặc không có lượng sử dụng được đánh dấu chưa định giá. Khi đặt ngân sách,
  yêu cầu thiếu giá/chi phí tháng chưa đối soát bị chặn để tránh âm thầm vượt trần.
- Đặt trước chi phí dự kiến trước khi gọi, giải phóng sau khi hoàn tất. Lease tác vụ
  15 phút; tác vụ quá hạn vẫn giữ phần dự trù ngân sách đến khi kiểm tra và đối soát.
  Số liệu tổng hợp SQL, có chi phí, token, giây STT, lỗi, p95, xu hướng ngày và cảnh báo.
- **Vận hành** kiểm DB và bucket MinIO thực; OpenAI/Gemini/ElevenLabs kiểm endpoint xác thực thật,
  có timeout/cache 60 giây và lịch sử mã lỗi. Không gọi sinh AI để kiểm health,
  không khẳng định model/hạn mức thanh toán sẵn sàng. Xem tác vụ lỗi/chờ, tra mã yêu cầu, thử lại tài liệu
  tải lên hoặc chấm phiên đã kết thúc đang lỗi, tối đa ba lần/giờ cho cùng tác vụ.
- Owner/billing đối soát ở bảng lượt AI lỗi/quá hạn/chưa định giá trên **Vận hành**,
  nhập chi phí USD và căn cứ sau khi kiểm provider. Bảng bao gồm lượt thành công
  chưa định giá, tối đa 100 lượt gần nhất theo công ty. Không đối soát tác vụ còn
  chạy trong lease; tác vụ quá hạn được chuyển lỗi khi đối soát. Nhật ký giữ giá cũ/mới.
- Bộ lọc ngày trên giao diện dùng UTC+7 và giữ ngày đã chọn sau tải lại; kỳ ngân sách
  và nhóm ngày trong báo cáo vẫn là UTC. Cảnh báo ngân sách ghi rõ tháng hiện tại.
- Nhật ký lọc theo công ty, người thao tác, loại sự kiện. Không ghi prompt, bản chép
  lời, tài liệu, password, seed MFA, mã khôi phục hoặc token kích hoạt.
- Thông báo trong ứng dụng có thời gian hiệu lực và phạm vi toàn nền tảng/một công ty;
  chỉ công ty thuộc phạm vi thấy thông báo qua chuông bên phải, cùng hàng tiêu đề trang.
  Mở chuông để xem chi tiết hoặc đánh dấu tất cả đã đọc; trạng thái đọc lưu riêng theo
  tài khoản/công ty trong PostgreSQL, đồng bộ thiết bị sau làm mới. Chỉ cập nhật UI
  đã đọc khi backend xác nhận; platform có thống kê đã đọc/chưa đọc theo tài khoản đang hoạt động. Danh sách tối đa 20 thông báo
  còn hiệu lực, làm mới khi mở, quay lại tab hoặc mỗi 60 giây khi tab đang hiển thị.
  Chưa có email/push.

## Dữ liệu nghiệp vụ và API hỗ trợ

| API | Phạm vi |
| --- | --- |
| `GET /api/v1/auth/quota` | Các vai tenant, tự suy tenant từ phiên |
| `GET /api/v1/platform/tenants/{id}/quota` | Platform; cùng bộ đếm với API tenant và cơ chế chặn |
| `POST /api/v1/auth/notices/{id}/read`, `/read-all` | Phiên hiện tại; idempotent, không đọc thông báo ngoài phạm vi/hết hiệu lực |
| `GET /api/v1/platform/notices/{id}/statistics` | Số tài khoản đang hoạt động trong phạm vi, đã đọc/chưa đọc; không phải xác nhận giao push |
| `GET /api/v1/platform/requests/{request_id}` | Owner/support; tối đa 200 usage/audit/job mỗi nhóm, chỉ metadata |
| `POST /api/v1/platform/jobs/{id}/retry` | Owner/support, scenario thất bại, lý do bắt buộc, kiểm lại quyền lead/dự án |
| `POST /api/v1/trainee/avatar-sessions`, `PATCH /{id}` | Sale sở hữu phiên; DH_live issued/connected/ended |

Receipt DH_live là quan sát best effort; mạng lỗi có thể thiếu receipt, không
chặn renderer local. Simli đã gỡ, không cần key hay dependency LiveKit.

Usage mới gắn request/actor/session/job từ context đã xác thực; STT/TTS phải gửi
`session_id` thuộc sale và đang luyện. Proxy production giữ Bearer ở server,
kiểm origin/role và trả `X-Request-ID`. Readiness voice cũng truyền token. Không
cần mở guard demo để dùng STT/TTS đã xác thực; vision/Kaggle/studio giữ guard riêng.
Quota hiển thị dùng/giới hạn/còn lại/kỳ UTC ở tổng quan công ty và chi tiết platform;
không đo được storage hoặc có lượt chưa định giá thì báo chưa xác định.

Nhật ký tenant được ghi cùng giao dịch cho quản lý tài khoản/nhóm/dự án/tài liệu,
kịch bản, giao bài, phiên/điểm/góp ý, đọc tài liệu/hoàn thành bài/chứng nhận/cấu hình.
Chỉ lưu ID/tên trường thay đổi/role/request, không sao chép nội dung. Login/logout,
đăng nhập sai/khóa và thay đổi bảo mật có tenant; lỗi HTTP của tài khoản đã xác thực
được ghi độc lập để rollback nghiệp vụ không làm mất mã hỗ trợ. Lỗi 500 trả thông
báo chung và request ID. Lượt cũ không được tự suy metadata còn thiếu.

Scoring/index/scenario có lịch sử PostgreSQL, snapshot và số lần chạy. Claim
nguyên tử chống hai worker nhận cùng job; heartbeat 30 giây gia hạn lease năm phút.
Khởi động và mỗi 60 giây phục hồi queued; running quá lease chuyển failed và báo
lỗi ở đối tượng nghiệp vụ. Không tự chạy lại khi mất lease: operator phải kiểm
provider/worker cũ trước retry để tránh phát sinh phí trùng. Retry scoring/index
qua API hiện có; scenario dùng API trên, tối đa ba lần/giờ. Payload/result không
xuất ra platform. Phiên đang luyện không vào hàng chờ chấm; trung bình điểm platform
chỉ lấy điểm final. Onboarding sale chỉ tính trainee hoạt động, tài liệu chỉ tính ready.

## AI Tracing (Langfuse Cloud)

- `/admin/ai-tracing` và `GET /api/v1/platform/traces[/{trace_id}]` chỉ cho owner/support;
  billing, viewer và các vai công ty không được truy cập, kể cả gọi API trực tiếp.
- Đặt secret và cấu hình **ở backend**, rồi khởi động lại backend:
  ```dotenv
  LANGFUSE_TRACING=true
  LANGFUSE_PUBLIC_KEY=<pk-lf-... của project>
  LANGFUSE_SECRET_KEY=<sk-lf-... của project>
  # EU Cloud: https://cloud.langfuse.com | US Cloud: https://us.cloud.langfuse.com | Self-hosted: http://localhost:3300
  LANGFUSE_HOST=https://cloud.langfuse.com
  ```
  Key phải có quyền ghi trace và đọc project; không đưa vào frontend hoặc `NEXT_PUBLIC_*`.
- Mặc định mẫu bật export khi có key. Có key nhưng tắt ghi vẫn đọc được lịch sử.
  Sau cấu hình, chạy một phiên luyện/tác vụ AI rồi tra mã công ty/phiên.
- Ghi các bước practice, classification, retrieval/fact-check, scoring/evaluation,
  lập chỉ mục tài liệu, scenario và provider LLM/embedding/STT/TTS. Worker hậu kiểm
  và lập chỉ mục tạo trace riêng; bước song song giữ tenant/session.
- Tracing chỉ export metadata kỹ thuật theo danh sách cho phép (`metadata_only_v1`):
  ID công ty/phiên/request/job/usage, provider/model, thời gian, token, lượng dùng,
  chi phí và lớp/mã lỗi. Không export prompt, tài liệu, bản chép lời, nội dung
  hội thoại/phản hồi, khóa provider, audio binary hoặc vector ở mọi provider.
  API không yêu cầu trường `io` từ Langfuse và không trả input/output, kể cả trace
  cũ đã lưu nội dung. UI không có ngăn Prompt/Phản hồi. Usage SQL vẫn chỉ lưu lượng dùng/metadata.
- Request ID do backend sinh, trả qua `X-Request-ID`; proxy practice giữ header và
  đưa mã vào lỗi để hỗ trợ tra cứu. Không tin request ID do client tự truyền.
  Sổ `usage_events` mới là nguồn đối soát quota/chi phí; không dùng số đếm trace để lập hóa đơn.
- Trang chỉ đọc trace có marker `dealmind` và đúng `APP_ENV`. Danh sách tối đa 100 trace,
  mặc định 50 trong bảy ngày, cửa sổ tối đa 31 ngày. Chi tiết tối đa 200 bước và báo
  thiếu khi vượt giới hạn. Nút «Mở Langfuse Cloud» trên giao diện cho phép chuyển nhanh
  sang console chuyên sâu của Langfuse.
  Marker ứng dụng/môi trường được lọc tại cloud và kiểm lại khi đọc; chi tiết loại
  bước khác tenant của root. Request ID/trạng thái lọc trước limit; pending là chưa
  có endTime và chưa báo lỗi. Token/thời gian chưa có giữ trống, không thay bằng 0/hiện tại.
  Chi tiết phân trang theo cursor, giữ root trong giới hạn 200 bước; lỗi cloud trả
  HTTP 503, không biến lỗi kết nối thành trace không tồn tại (404).
- Export bất đồng bộ trong bộ nhớ: lỗi Langfuse không làm thất bại nghiệp vụ; khi
  mất mạng hoặc worker bị dừng đột ngột có thể thiếu trace. UI báo lần export lỗi gần
  nhất của process xử lý request. SDK flush lúc tắt máy chủ; chưa có hàng đợi bền/replay trace.
- Cấu hình quyền project và thời gian giữ trace ở Langfuse riêng. Retention/purge
  tenant trong DealMind không tự xóa nội dung đã gửi sang Langfuse. Bản vá chỉ chặn
  export mới và ngăn API/UI đọc nội dung cũ; chủ project cần xử lý các trace đã lưu
  nội dung trực tiếp tại Langfuse. Kiểm dữ liệu synthetic trên staging trước khi bật cho khách thật.

Nguồn API: [Observations API v2: fields, filters và cursor](https://langfuse.com/docs/api-and-data-platform/features/public-api).

## Quyền đội vận hành

| Mức quyền | Quyền ghi |
| --- | --- |
| Owner | Mọi thao tác, gồm đội platform và chính sách/xóa dữ liệu |
| Support | Hồ sơ/vòng đời công ty, tài khoản quản trị công ty, retry, thông báo, báo cáo backup |
| Billing | Gói, giá AI, hạn mức, ngày sử dụng, thanh toán và đối soát |
| Viewer | Chỉ đọc metadata nền tảng, không có AI Tracing |

Admin cũ mặc định owner. Admin mới phải đổi mật khẩu tạm. Không tự khóa/hạ quyền
chính mình và luôn phải còn một owner hoạt động. Đổi quyền/khóa thu hồi phiên.

## Backup, lưu giữ và kết thúc dịch vụ

- Màn Vận hành cho **ghi nhận bằng chứng thủ công** thời điểm/kết quả backup và kiểm
  khôi phục. Không chạy backup hoặc tuyên bố đã khôi phục. Thực hiện backup DB,
  volume MinIO và kho kịch bản theo [deploy-manual.md](deploy-manual.md) trước. Lịch backup/job vẫn do hạ tầng triển khai cấu hình.
- Thời gian giữ audio/phiên mặc định tắt. Chỉ xóa phiên đã kết thúc; audio đi theo
  phiên bị xóa cũng được dọn. Giảm số ngày có thể xóa dữ liệu cũ ở lần chạy bảo trì tới.
- Yêu cầu xóa phải nhập đúng tên công ty và lý do, chờ ít nhất bảy ngày, khóa công ty
  ngay. Hủy được trước hạn, công ty vẫn tạm ngưng để owner kiểm tra rồi mở lại.
- Bảo trì **mặc định xem trước**, nên chạy theo tenant và đối chiếu backup trước khi áp:
  ```powershell
  $env:PYTHONPATH='src'
  ./.venv/Scripts/python.exe -m backend.platform_maintenance --tenant COMPANY_ID
  # Chỉ chạy sau khi đã xem kế hoạch và kiểm tra bản sao lưu:
  ./.venv/Scripts/python.exe -m backend.platform_maintenance --tenant COMPANY_ID --execute
  ```
  Chưa cài scheduler tự chạy. Không có `--tenant` sẽ xét mọi hồ sơ đã cấu hình.
- Purge chỉ chạy tenant đã khóa, đến hạn, không chứa admin nền tảng và không còn
  usage chạy/chưa đối soát hoặc durable job queued/running. Dọn object đúng namespace, thư mục studio đúng hash
  tenant và dữ liệu nghiệp vụ. Giữ tombstone tenant, nhật ký, chi phí và tài chính.
  Dữ liệu legacy không có tenant không tự đoán quyền sở hữu để xóa.
- MinIO/đĩa và PostgreSQL không có giao dịch chung. Nếu dọn object lỗi giữa chừng,
  DB chưa chốt, khắc phục rồi chạy lại; cần backup để phục hồi object đã xóa. Không
  dùng thao tác purge như một cách thử tính năng trên công ty đang sử dụng.

## Phạm vi đã nghiệm thu local

Test API/security/tenant isolation, quota cạnh tranh, tiền Decimal, retention/purge
bằng fixture riêng; migration/check khớp DB; typecheck/build frontend và mở các
trang admin trên trình duyệt. Không gọi AI trả phí hoặc chạy purge dữ liệu khách thật
để nghiệm thu. Chưa triển khai production, chưa đo tải/SLA hoặc chạy khôi phục VM thật.
