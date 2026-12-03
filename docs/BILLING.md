# Đăng ký gói và Stripe

Admin công ty đăng ký tại `/cong-ty/goi-dich-vu`; lead xem gói và hạn mức chung
tại `/lead/goi-dich-vu`. Backend suy tenant từ phiên đăng nhập; lead không có quyền
tạo Checkout, mở cổng thanh toán hoặc đối soát. Không có tự đăng ký tài khoản.
Admin công ty mở trang gói qua **Tài khoản & công ty → Gói dịch vụ** ở cuối sidebar;
trang này không còn là mục trong menu điều hướng chính.

Migration `b470c91a820e` đồng bộ catalog với báo cáo FinOps đã chốt: chỉ đổi từng
giá/hạn mức còn bằng mặc định cũ, giữ cấu hình riêng của operator và override công ty.
Scale mở đăng ký qua Stripe Checkout và nâng cấp từ Standard/Enterprise như các gói trả phí khác.
Migration `d9a6f10b7c42` khôi phục quota riêng từng dịch vụ theo quyết định mới;
giữ giá bán, storage, ngân sách nội bộ và giá thuê bao đã ký.

Sau đo API thật với Terra/GPT-4.1/mini, migration `c84f2e67a913` áp giá tháng mới
3.390.000 / 10.190.000 / 29.490.000 VND theo lựa chọn định giá trên mẫu hiện tại.
Giữ mọi quota công khai và thuê bao đã ký; DEMO vẫn gia hạn 8.990.000 VND.
Cơ sở chi phí, giả định dự phòng/margin và chứng từ request nằm trong
[báo cáo FinOps](AI_COST_AND_PRICING_REPORT.md).

| Gói | VND/tháng | Users | Lưu trữ | Phiên/tháng | STT phút/tháng | TTS ký tự/tháng | Kịch bản lượt/tháng | Nạp token/tháng |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Free | 0 | 3 | 20 MiB | 30 | 0 | 0 | 4 | 50.000 |
| Standard | 3.390.000 | 15 | 500 MiB | 250 | 600 | 500.000 | 20 | 250.000 |
| Enterprise | 10.190.000 | 45 | 3 GiB | 800 | 3.000 | 1.500.000 | 60 | 1.000.000 |
| Scale | 29.490.000 | 110 | 10 GiB | 2.500 | 5.000 | 5.000.000 | 200 | 4.000.000 |

Đây là **cấu hình quyền sử dụng sản phẩm**, không phải trung bình khách hàng đã đo.
Phiên/STT khôi phục mức cũ; các quota mới được đặt để có dư địa so với mức cơ sở
trong báo cáo. TTS lấy mốc mẫu voice 1.633 ký tự/phiên: đủ 250/800/2.500 phiên voice
cần khoảng 408.250/1.306.400/4.082.500 ký tự, trước buffer. Đây là ngoại suy một mẫu.

- `sessions_month`: đếm phiên bắt đầu, gồm chat và voice; các bước Customer,
  classifier, fact-check và grader thuộc cùng dịch vụ luyện, không trừ thêm phiên.
- `voice_seconds_month`: giây audio gửi lên STT, đo từ audio thực, giữ chỗ trước gọi.
- `tts_characters_month`: ký tự gửi để sinh audio TTS; cùng bộ đếm cho OpenAI/Gemini.
  Phát lại từ cache không gọi provider thì không trừ thêm ký tự.
- `scenario_runs_month`: mỗi yêu cầu trích claim hoặc sinh/sửa cây tính một lượt,
  kể cả đã chạy rồi thất bại. Các bước sửa tự động trong cùng build không thêm lượt.
  Dùng event `scenario_action`/provider `dealmind` chi phí 0 để đếm thao tác local;
  request LLM thực vẫn ghi riêng dưới service `scenario` và tính chi phí thật.
- `ingestion_tokens_month`: token embedding của tài liệu mới/tái nạp; service
  `ingestion` dùng cùng rate embedding, **không** tính query embedding khi tra cứu.
  Giữ chỗ theo ước tính bảo thủ, chốt usage khi provider trả; nếu mất usage giữ
  dự trù đến khi đối soát. Giữ chỗ/lỗi không rõ usage cũng tính vào số còn lại.

Các quota độc lập, không tự chuyển phần dư giữa dịch vụ. Mọi counter theo tenant,
tháng UTC, cùng khóa/reservation với kiểm soát chi phí; giữ cả attempt lỗi cần đối soát.
Free chưa có trial một lần 7 ngày. Công ty/lead thấy các quota trên; USD, chi phí,
reservation tiền và tác vụ đồng thời chỉ ở platform, **không trả qua API khách hàng**.
Trong trang công ty/lead, các thanh xếp thành các hàng dọc; nhãn «x% đã sử dụng»
nằm cạnh tên dịch vụ. Hạn mức chỉ xuất hiện một lần cạnh lượng đã sử dụng.
Ngày «Kỳ mới» dùng chung chỉ hiển thị một lần ở đầu thẻ; nếu các hạn mức thật sự
có ngày làm mới khác nhau thì giữ ngày riêng cho từng mục.
Phần trăm làm tròn xuống số nguyên, dưới 1% hiển thị «0% đã sử dụng».
Mục không giới hạn cũng hiển thị «0% đã sử dụng» theo quy ước giao diện,
không lặp lại dòng còn lại. Quota 0 hoặc số liệu chưa xác nhận không gán %. Màu vàng từ
80%, đỏ từ 100%; số % có thể vượt 100 nhưng thanh luôn nằm trong khung.
Bảng so sánh bốn gói chỉ hiển thị ở admin công ty, không hiển thị ở lead.
Lưu trữ hiển thị MB/GB theo quy ước nhị phân của catalog
(1 MB = 1.024² byte, 1 GB = 1.024³ byte); backend vẫn lưu/kiểm bằng byte.
STT hiển thị giờ/phút/giây. Hết quota dịch vụ mở popup đúng hạn mức;
lỗi provider/thiếu giá/cần đối soát/ngân sách nội bộ báo lỗi vận hành, không gợi mua gói.
Ngân sách nội bộ Free/Standard/Enterprise/Scale là 3/35/105/305 USD sau đo mới;
tác vụ đồng thời 2/5/15/15 vẫn bảo vệ chi phí;
operator cần theo dõi và xử lý khi chạm guard, không biến nó thành quyền lợi công khai.

Công ty tạo mới bắt đầu với Free; công ty hiện hữu giữ giá thuê bao đã ký và
override riêng, nhận mặc định quota mới nếu chưa cấu hình khác. Có thể chọn
Free hoặc đăng ký trả phí. Cách đếm tài khoản giữ như hệ thống hiện tại: mọi tài
khoản hoạt động trong công ty, gồm company_admin, lead và trainee. Các quyền tính
năng quảng cáo trong báo cáo gốc (số dự án, persona, xuất báo cáo, SLA) chưa được
áp dụng thêm trong tính năng này. Hạn mức bổ sung có thời hạn vẫn do platform cấp,
chưa có mua thêm tự động/credit chung.

Rate seed/preset và DB được đồng bộ theo giá Standard trả phí xác minh 13/10/2026:
GPT-4.1-mini input/cache/output 0,40/0,10/1,60 USD/triệu token;
GPT-4.1 2/0,50/8; Terra 2/0,20/12 và cache-write 2,50 USD/triệu token.
Metering tách cache-write khỏi input/cache-read, completion đã gồm reasoning;
Terra và GPT-6 Luna giữ chỗ input theo đơn giá ghi cache cao hơn.
GPT-6 Luna 0,10/0,01/0,50 cho short context; Gemini 2.5 Flash/3.5 Flash-Lite
0,30/0,03/2,50 cho text; Scribe v2 0,22 USD/giờ; Gemini TTS dùng input/output
token 0,50/10 USD/triệu, không seed đơn giá theo ký tự.
Nguồn: [OpenAI GPT-4.1-mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini),
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna),
[Google](https://ai.google.dev/gemini-api/docs/pricing),
[ElevenLabs](https://elevenlabs.io/pricing/api).
Giá đúng provider/model/đơn vị; không tự ánh xạ model qua provider khác.
GPT-6 Luna có thêm rate cache-write 0,125 USD/triệu token. Giá này chưa bao gồm
long context, vùng lưu trữ hoặc tier khác;
cần cấu hình/đối soát riêng nếu bật. Không áp giá mới ngược vào usage đã ghi.
10 usage local cũ chưa định giá vẫn giữ nguyên và chặn ngân sách tháng đó đến khi
operator đối soát; không tự coi lỗi xác thực hoặc thiếu usage là miễn phí.

## Cấu hình

Chỉ backend đọc các biến sau trong `.env` (hoặc `backend.env` trên VM):

```dotenv
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_RETURN_URL=http://localhost:3000/cong-ty/goi-dich-vu
```

Production dùng URL HTTPS của trang gói dịch vụ (hoặc `/api/payments/stripe/return`
trên frontend, có route chuyển về trang gói), không có query/fragment; không
đưa khóa vào `NEXT_PUBLIC_*`. Giá lấy từ `service_plans`, không nhận số tiền hay
tenant từ request. Giá VND gửi nguyên đồng, USD gửi cent; không nhân VND với 100.
`STRIPE_CURRENCY` không thay tiền tệ của gói vì mỗi gói đã có currency trong DB.
API REST được ghim `2025-06-30.basil`, dùng httpx sẵn có và HMAC SHA-256 từ thư viện chuẩn.

Ứng dụng tự tạo/tái sử dụng cấu hình Customer Portal riêng mang metadata
`app=dealmind`, cho phép cập nhật phương thức thanh toán, xem hóa đơn và **hủy cuối kỳ**;
tắt đổi sản phẩm/gói và prorations. Không cần có sẵn cấu hình Portal mặc định trên
Dashboard. Bản này dùng giá cố định, không bật coupon hoặc immediate cancellation,
một gói/tháng, không thuế tự động hay giảm giá. Nâng cấp dùng luồng xác nhận riêng
bên dưới; hạ gói cần hủy gia hạn và hết kỳ. Bảng giá thay đổi không đổi hợp đồng cũ.
Màn gói hiển thị riêng giá gia hạn theo đăng ký hiện tại. Nếu chọn lại gói trong
khi Checkout còn mở mà giá/tiền tệ catalog đã đổi, backend expire link cũ và tạo
link đúng giá mới; link cùng giá được tái sử dụng. Checkout đã hoàn tất phải đối soát.

Tạo snapshot webhook tới backend:

```text
POST https://<backend>/api/v1/billing/webhook
```

Chọn API version Basil và các sự kiện:

- `checkout.session.completed`
- `checkout.session.async_payment_succeeded`
- `checkout.session.expired`
- `invoice.paid`
- `invoice.payment_failed`
- `customer.subscription.updated`
- `customer.subscription.deleted`

Nếu đi qua reverse proxy cùng domain, cần chuyển tiếp nguyên body và header
`Stripe-Signature` tới FastAPI. Không chuyển webhook qua BFF yêu cầu đăng nhập.
Chạy local bằng Stripe CLI:

```bash
stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.expired,invoice.paid,invoice.payment_failed,customer.subscription.updated,customer.subscription.deleted --forward-to localhost:8000/api/v1/billing/webhook
```

Copy signing secret của chính listener vào `STRIPE_WEBHOOK_SECRET`, restart backend.
API key và webhook phải cùng test/live mode và cùng Stripe account. Không dùng
`stripe trigger` đơn lẻ để cấp gói: subscription cần được tạo qua ứng dụng để có
customer/metadata/Checkout khớp tenant. Có thể chạy luồng test Checkout với thẻ
test Stripe; không nhập thẻ thật trong test mode.

## Cấp gói và hạn mức

Admin có thuê bao Stripe active, đã thanh toán và chưa tắt gia hạn có thể bấm
**Nâng cấp gói** ở gói cao hơn cùng tiền tệ và giá lớn hơn hợp đồng hiện tại.
`POST /billing/upgrade` mở Stripe Portal `subscription_update_confirm`: admin xem
chênh lệch theo thời gian còn lại, xác nhận và thực hiện xác thực thẻ trên Stripe.
Cấu hình riêng chỉ cho đổi sang giá đã chọn, dùng `always_invoice`, không tạo
thuê bao thứ hai hoặc tự thu tiền từ thao tác mở trang. Hạ gói vẫn cần hủy và hết kỳ.

Migration `13c393f3b580` thêm snapshot `tenant_subscriptions.upgrade` do server tạo,
giữ giá mới/cũ và price ID. Khi Stripe đổi giá, ứng dụng giữ hạn mức gói cũ đến khi
đọc được hóa đơn đã trả đủ. Hóa đơn chênh lệch phải gồm đúng credit giá cũ và debit
giá đã chọn, cùng subscription/item/kỳ; không gia hạn thêm tháng hoặc reset usage.
Gia hạn sau nâng cấp dùng snapshot giá mới, không lấy lại giá catalog có thể đã đổi.
Snapshot được giữ để đối soát kể cả metadata subscription vẫn mang mã gói ban đầu.
Khi nâng cấp tiếp lên Scale, snapshot mới giữ snapshot gói nguồn để đối soát đúng
hóa đơn trước đó trong lúc chờ xác nhận. Hóa đơn nâng cấp trước đã trả không chặn
nâng cấp tiếp; hóa đơn mới chưa trả vẫn giữ gói hiện tại. Snapshot nguồn không
cho phép quay về gói thấp hơn sau khi Scale đã thanh toán.
Lead không được mở luồng nâng cấp. Chưa hỗ trợ thuế/coupon/credit balance hoặc
hóa đơn nhiều dịch vụ trong luồng này; hóa đơn không khớp bị chặn đối soát.

Redirect thành công không cấp quyền. Webhook ký hợp lệ (raw body, hạn 300 giây)
hoặc nút «Cập nhật thanh toán» đọc lại trạng thái hiện tại từ Stripe, kiểm customer,
metadata tenant/gói, giá đã chốt, tiền tệ và hóa đơn đã trả đủ. Hóa đơn được ghi vào
`platform_payments` một lần bằng mã invoice; khóa dòng tenant ngăn xử lý lặp đồng thời.
Webhook cũ đọc lại subscription hiện tại, không ghi đè bằng trạng thái cũ trong event.
Thời gian quyền trả phí lấy từ kỳ của **dòng hóa đơn đã thanh toán**, không từ kỳ
subscription có thể đã sang tháng chưa trả. Webhook lỗi được trả non-2xx để Stripe retry.

Hủy gia hạn giữ quyền đến `paid_until`; hết hạn thanh toán tự dùng hạn mức Free
khi kiểm quyền, không xóa dữ liệu hay khóa đăng nhập. Hạn mức vượt Free chỉ chặn
thao tác tiêu thụ mới, không xóa tài khoản/tài liệu. Override hạn mức và trạng thái
khóa/xóa/hết hạn do quản trị nền tảng đặt vẫn giữ nguyên; Stripe không tự mở khóa
hoặc xóa override. Nếu công ty bị khóa/hết hạn thủ công, liên hệ quản trị nền tảng.
Job xóa dữ liệu công ty chặn khi còn đăng ký/Checkout Stripe chưa chấm dứt và đối
soát, tránh xóa liên kết khách hàng trong khi Stripe vẫn tiếp tục thu tiền.

Phiên/STT/ngân sách reset đầu tháng UTC theo bộ đếm hiện hữu, độc lập ngày gia hạn
Stripe; đăng ký lại không xóa usage. Dung lượng hoặc chi phí chưa đo/định giá đủ
hiển thị chưa xác nhận, không giả định còn dư. Đây là hạn mức công ty, không phải
hạn mức riêng của đội lead. Chi phí AI USD là ngân sách sử dụng, không phải số dư thanh toán Stripe.

Nút đối soát đồng bộ hóa đơn mới nhất. Webhook `invoice.paid` đối soát đúng mã hóa
đơn kể cả đến muộn hoặc thuộc thuê bao cũ; dùng snapshot giá đã được cấp phép,
không đổi ngược gói hiện tại. Invoice chưa đủ thông tin/snapshot trả lỗi để retry
và cần quản trị đối chiếu, không tự nhập số tiền chưa xác minh.

Webhook nhận `charge.refunded`, `refund.created/updated/failed` và
`charge.dispute.created/updated/closed/funds_withdrawn/funds_reinstated`. Đọc lại
charge/dispute hiện tại và liên kết invoice qua Invoice Payments API, chống sự
kiện lặp hoặc sai thứ tự. Theo quyết định chủ sản phẩm, giữ quyền sử dụng và gắn
cảnh báo ở bảng quản trị; lưu số tiền hoàn/trạng thái tranh chấp theo hóa đơn.
Các liên kết không đơn nghĩa cần xử lý thủ công; không suy từ customer đơn lẻ.

## Doanh thu và lịch sử giao dịch nền tảng

Biểu đồ cột doanh thu nằm trong bảng điều khiển `/admin#doanh-thu`, đọc sổ
`platform_payments` qua `GET /platform/revenue`. Lọc công ty, ngày thanh toán
(hai đầu bao gồm), nguồn và phân trang lịch sử giao dịch gấp gọn bên dưới.
Các tham số `revenue_*` tách khỏi số liệu sử dụng AI; sidebar không có tab riêng.
Link `/admin/doanh-thu` cũ chuyển về dashboard và giữ bộ lọc/phân trang.

Mặc định tháng UTC hiện tại; `daily` tổng hợp trên toàn bộ bộ lọc và cùng nguồn
với tổng kỳ, không lấy từ trang giao dịch đang xem. Cột theo ngày thực tế, tách
tiền thu thật/thủ công, test và chưa xác minh; tooltip/bảng từng ngày giữ số tiền
chính xác. Có chọn currency khi có nhiều loại; VND và USD không cộng chung.
Số tiền trả dưới dạng chuỗi nguyên đơn vị nhỏ; BigInt cộng và định dạng trên UI.

Migration `10f1894b0301` thêm `source`: `manual`, `stripe_live`, `stripe_test`,
`stripe_unknown`. Chỉ manual có audit `payment.record` được backfill; Stripe cũ
giữ unknown đến khi đọc lại provider. Hóa đơn mới lấy `livemode` trực tiếp từ
Stripe; API nhập thủ công tự đặt source, không cho client giả nguồn. Test/unknown
không tính vào tiền thu thật. Ba hóa đơn DEMO đã được GET Stripe xác minh test,
tổng 8.933.358 VND; tiền thu thật ghi nhận tại lần kiểm tra là 0 VND. Sổ giao dịch
và audit vẫn nằm trong DB (`platform_payments`, `platform_audit`); các file
receipt/snapshot kiểm tra đã xóa theo yêu cầu dọn file.

Đây là tiền thu gộp đã ghi nhận, chưa trừ phí/thuế hoặc phân bổ doanh thu kế toán.
Bảng điều chỉnh hiển thị riêng tiền hoàn và số còn lại sau hoàn, theo ngày thanh
toán gốc của hóa đơn trong bộ lọc; chưa trừ tranh chấp và không phải dòng tiền
ròng theo ngày hoàn. Gói lịch sử lấy snapshot/audit của hóa đơn, không lấy gói
hiện tại. Lịch sử chỉ gồm hóa đơn đã đối soát
và thanh toán nhập thủ công; chưa nhập toàn bộ invoice cũ/pending/failed từ Stripe.

## Kiểm chứng

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_api/test_billing.py tests/test_api/test_platform_console.py tests/test_api/test_platform.py tests/test_db_schema.py
./.venv/Scripts/python.exe -m alembic check
cd src/frontend
npm run typecheck -- --incremental false
npm run build
```

Nguồn API: [Checkout subscriptions](https://docs.stripe.com/payments/checkout/build-subscriptions),
[webhook verification](https://docs.stripe.com/webhooks),
[đơn vị tiền tệ](https://docs.stripe.com/currencies#zero-decimal),
[Customer Portal](https://docs.stripe.com/api/customer_portal/sessions/create),
[xác nhận nâng cấp và chênh lệch](https://docs.stripe.com/customer-management/portal-deep-links),
[invoice line Basil](https://docs.stripe.com/api/invoice-line-item/object?api-version=2025-06-30.basil).
