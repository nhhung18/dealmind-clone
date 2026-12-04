# DealMind — Frontend

Landing page giới thiệu dự án **DealMind AI Agent** (mã đề `BDSO2O-08`).
Đây cũng là nền frontend cho sản phẩm: design token, font và layout đã dựng
sẵn để các màn hình sau (role-play, báo cáo phiên, hàng đợi duyệt) dùng lại.

## Chạy

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

| Lệnh | Việc |
| --- | --- |
| `npm run dev` | Dev server |
| `npm run build` | Build production |
| `npm run start` | Chạy bản đã build |
| `npm run typecheck` | Kiểm tra type, không emit |

## Stack

- **Next.js 15** App Router + **React 19** — page hiện là static, prerender sẵn
- **TypeScript** strict
- **Tailwind CSS v4** — cấu hình bằng CSS (`app/globals.css`), không có `tailwind.config.js`
- **next/font** — Be Vietnam Pro (toàn bộ display & body, nạp subset `vietnamese`), Geist Mono (mã kỹ thuật, token)

## Design system

Biểu đồ doanh thu theo ngày nằm ngay trong dashboard `/admin#doanh-thu`; tách
thử nghiệm/chưa xác minh và giữ currency riêng. Badge nguồn trong bảng chỉ ghi
`Stripe`; phân loại nội bộ và tổng tiền thu vẫn giữ nguyên. Lịch sử giao dịch gấp gọn bên dưới,
lọc công ty/ngày/nguồn, phân trang qua tham số `revenue_*`. Đọc DB thật qua API
platform; hồ sơ công ty có link tới khối này. Route `/admin/doanh-thu` cũ chuyển
về dashboard, không còn mục sidebar riêng.

Toàn bộ token nằm trong [`app/globals.css`](app/globals.css). Không hardcode
màu trong component — luôn đi qua token.
Theme `.platform-console` chỉ bao cột nội dung admin, tương tự `.company-console`;
sidebar desktop/mobile dùng `AppNav` chung và không bị theme nội dung ghi đè.

**Màu.** Chủ đạo trắng + xanh dương `#1256D3`. Neutral cố ý lệch xanh
(`#F3F6FB`, `#61748F`) thay vì xám trung tính. Đỏ `#C42A3D` **chỉ** dùng cho
cảnh báo sai thông tin (F-08) — không dùng làm màu trang trí, nếu không cảnh
báo sẽ mất trọng lượng.

**Light theme duy nhất.** Token khai báo trên `:root` và map vào utility
Tailwind qua `@theme inline` — bắt buộc có `inline`, nếu không Tailwind sẽ đóng
băng giá trị lúc build.

**Font.** Be Vietnam Pro (toàn bộ display & body, tối ưu chuẩn tiếng Việt)
/ Geist Mono (mã `F-xx`, chỉ số, trích dẫn tài liệu).

## Cấu trúc

Năm trang, mỗi trang trả lời một câu hỏi của khách hàng:

| Route | Trả lời | Section |
| --- | --- | --- |
| `/` | DealMind là gì? | Hero · ProofStrip · ValueProps · HomeCards · CTA |
| `/van-de` | Doanh nghiệp đang mất gì? | Problem · PullQuote · Roles |
| `/cach-hoat-dong` | Sale luyện tập thế nào? | HowItWorks · Rubric |
| `/bang-chung` | Vì sao tin được điểm của AI? | StarFeatures · Metrics |
| `/trien-khai` | Bắt đầu từ đâu? | Rollout · ProductScope · CTA |

Ba khu vực tách bằng route group, nên khung giao diện không lẫn vào nhau —
trang đăng nhập và khu vực app không dùng Nav/Footer của phần giới thiệu.

```
middleware.ts        chặn khu vực app, điều hướng theo vai trò
app/
  layout.tsx         font, metadata, script chống nháy theme (khung chung)
  globals.css        design token + component atom
  (marketing)/       Nav + Footer giới thiệu
    layout.tsx  page.tsx  van-de/  cach-hoat-dong/  bang-chung/  trien-khai/
  (auth)/
    login/           trang đăng nhập, không có chrome marketing
  (app)/             khung đã đăng nhập: sidebar + vùng nội dung
    layout.tsx
    not-found.tsx
    trainee/  lead/  admin/
      page.tsx         bảng điều khiển của vai trò
      [...slug]/       mọi mục còn lại trong sidebar
  actions/
    auth.ts          server action login / logout → backend /api/v1/auth
components/
  Nav, ThemeToggle, PageHeader, PageNav, SiteFooter
  Hero, SessionCard      ← card phiên luyện, tâm điểm của trang chủ
  ValueProps, HomeCards, CTA
  Problem, PullQuote, Roles
  HowItWorks, Rubric
  StarFeatures, Metrics
  Rollout, ProductScope
  LoginForm
  app/
    AppNav           sidebar cố định + ngăn kéo mobile
    PageShell        tiêu đề trang + nhãn số liệu minh hoạ
    FeaturePlaceholder
    Icon, ui         icon set và khối dùng chung (thẻ số, panel, thanh điểm)
    kit              bảng, badge, chấm trạng thái, thanh tỷ lệ, dòng cấu hình
    Filters          ô tìm kiếm, chip lọc, nút thao tác ghi
    admin/           UsersView, TeamsView, ProjectsView, DocsView, PersonasView,
                     RubricView, SettingsView, AuditView, form (mảnh form dùng chung)
    lead/            QueueView, PeopleView, ScenarioStudio, ProjectDocuments, KnowledgeTabs
    trainee/         PracticePage, PracticeRoom, CallRoom, PracticeTabs, ScenarioPicker, StudyView
lib/
  nav.ts             thứ tự đọc — nav, card, nút trước/sau đều lấy từ đây
  app-nav.ts         sidebar theo vai trò (nguồn duy nhất)
  site.ts            thông tin liên hệ (CẦN ĐIỀN trước khi lên production)
  roles.ts           vai trò + khu vực tương ứng
  auth.ts            danh sách tài khoản dùng thử để hiện trên trang đăng nhập
  backend.server.ts  địa chỉ backend cho code phía server
  session.ts         ký/đọc cookie phiên
  session.server.ts  đọc phiên trong server component
  use-mic.ts         hook đo mức micro thật (Web Audio), dùng ở phòng gọi
  demo/
    org.ts           cơ cấu tổ chức + hàm tính điểm (nguồn chung)
    sessions.ts      hàng đợi duyệt + phiên mẫu có transcript
    trainee.ts       lộ trình, tài liệu, lịch sử điểm, kịch bản phòng luyện
    call.ts          kịch bản cuộc gọi có thời lượng, nhắc trực tiếp, cấu hình giọng
    scenario.ts      xưởng kịch bản: tài liệu mẫu, trích claim, sinh cây, cổng đo
```

Nội dung viết thẳng trong từng component (mảng const ở đầu file) để sửa copy
không phải lần qua nhiều lớp.

## Đăng nhập & phân quyền

Trang `/login` là cầu nối giữa phần giới thiệu và hệ thống thật. Sau khi đăng
nhập, người dùng được đưa thẳng tới khu vực của vai trò mình.

| Vai trò | Tài khoản | Mật khẩu | Vào |
| --- | --- | --- | --- |
| Sale tập sự | `trainee@dealmind.vn` | `Trainee@123` | `/trainee` |
| Trưởng nhóm | `lead@dealmind.vn` | `Lead@123` | `/lead` |
| Quản trị | `admin@dealmind.vn` | `Admin@123` | `/admin` |

Ba tài khoản này nằm trong database, tạo bằng `PYTHONPATH=src python -m backend.db.seed`
(sau `alembic upgrade head`). Trang đăng nhập chỉ gợi ý điền sẵn tài khoản quản trị.
Không có tự đăng ký: admin tạo tài khoản ở «Tài khoản & phân quyền» rồi cấp cho từng người.

Muốn các màn quản trị có dữ liệu để demo, chạy thêm
`PYTHONPATH=src python -m backend.db.demo_seed` (xem README gốc); tài khoản demo
mới dùng mật khẩu `Demo@123`.

### Khu vực quản trị

Sau khi đăng nhập là layout sidebar: cột cố định bên trái trên màn rộng, ngăn
kéo trượt trên màn hẹp. Chức năng gom thành nhóm theo từng vai trò.

| Vai trò | Nhóm trong sidebar | Số mục |
| --- | --- | --- |
| Sale tập sự | Tổng quan · Học & luyện · Kết quả · Chứng nhận | 10 |
| Trưởng nhóm | Tổng quan · Duyệt & thẩm định · Đội ngũ · Báo cáo | 11 |
| Quản trị công ty (`/cong-ty`) | Tổng quan · Người dùng · Tri thức · Huấn luyện · Vận hành | 10 |
| Quản trị hệ thống (`/admin`) | Nền tảng, sử dụng, vận hành, AI Tracing, bảo mật | 11 (ẩn theo quyền) |

Có hai tầng quản trị. **Quản trị hệ thống** (`admin`) ở `/admin`: danh sách công ty,
tạo/khoá công ty và trang `/admin/cong-ty/<mã>` để cấp, khoá, đặt lại mật khẩu tài khoản
quản trị công ty ([`CompanyDetailView.tsx`](components/app/admin/CompanyDetailView.tsx),
[`app/actions/platform.ts`](app/actions/platform.ts)) — không xem dữ liệu nội bộ.
**Quản trị công ty** (`company_admin`) đăng nhập vào thẳng `/cong-ty`, là khu quản trị
nội bộ của đúng công ty tài khoản thuộc về; backend suy ra công ty từ token nên frontend
không gửi mã công ty. Các màn khu này khai báo ở
[`company-pages.tsx`](components/app/admin/company-pages.tsx), điều hướng ở
`APP_NAV.company_admin` ([`lib/app-nav.ts`](lib/app-nav.ts)).

Tổng quan công ty dùng [`CompanyOverview.tsx`](components/app/admin/CompanyOverview.tsx):
biểu đồ phiên luyện 14 ngày theo UTC+7 từ `daily_sessions` của `GET /api/v1/admin/analytics`,
biểu đồ trạng thái chấm điểm toàn thời gian và hạn mức còn lại. Ngày không có phiên hiển thị 0;
chưa có dữ liệu hoặc lỗi tải có trạng thái riêng. Đã bỏ khối «Chức năng quản trị».
**Gói dịch vụ** nằm ở cuối sidebar, vẫn truy cập được khi thu gọn menu;
catalog lấy từ backend: Standard 3.390.000đ, Enterprise 10.190.000đ, Scale
29.490.000đ/tháng; cả ba gói đăng ký hoặc nâng cấp qua Stripe. Mỗi dịch vụ có quota riêng: phiên luyện, STT,
TTS ký tự, lượt xử lý kịch bản và token nạp tài liệu, cùng users/storage.
Trang hạn mức/tổng quan công ty và lead hiện số đã dùng/còn lại của từng dịch vụ.
USD/chi phí và tác vụ đồng thời chỉ ở platform; API khách hàng cũng bỏ các trường
này. Hết quota dịch vụ mở popup; lỗi ngân sách nội bộ/đối soát không gợi mua thêm gói.
Giá gia hạn theo đăng ký cũ hiển thị riêng, không lấy giá catalog mới để mô tả
giá đã ký. Scale có nút đăng ký/nâng cấp theo quyền và trạng thái thanh toán từ backend.
Form hạn mức nền tảng nhập dung lượng bằng GB (1 GB = 1.024 MB), STT bằng phút;
áp dụng cho gói, hạn mức công ty và hạn mức bổ sung. Cho phép số thập phân,
quy đổi và làm tròn về byte/giây nguyên khi gửi backend. Trống/0 giữ quy ước hiện tại;
mở rồi lưu nguyên hạn mức không đổi dữ liệu, kể cả dung lượng nhỏ hoặc giây lẻ.
`placement: "account"` giữ khai báo route trong nguồn điều hướng chung.

Giao diện nội dung quản trị công ty được giới hạn bằng `.company-console` trong
[`app/company-console.css`](app/company-console.css), tái sử dụng token và component chung.
Class này chỉ bao cột nội dung; navbar desktop/mobile dùng `AppNav` cùng chiều rộng
256px và style chung với lead/sale, không nhận token hoặc style của theme nội dung.
[`cong-ty/template.tsx`](app/(app)/cong-ty/template.tsx) thêm đường về tổng quan, liên kết
bỏ qua điều hướng và khởi động lại animation khi chuyển trang. Các thẻ xuất hiện lần lượt,
biểu đồ cột lớn dần từ đáy, hộp thoại có chuyển động ngắn; `prefers-reduced-motion`
tắt animation và transition. Bảng cuộn trong khung, thẻ số liệu hai cột trên mobile;
form cấu hình chia hai cột từ desktop. Theme không áp dụng cho lead/sale/platform.

Màn **Tài khoản & phân quyền** (`/cong-ty/nguoi-dung`) đã chạy thật: trang server
lấy danh sách từ `GET /api/v1/admin/users`, còn thêm / sửa / gán vai trò / khoá /
đặt lại mật khẩu đi qua server action trong `app/actions/admin-users.ts`
([`UsersView.tsx`](components/app/admin/UsersView.tsx)). Mật khẩu do admin đặt
(có nút tạo ngẫu nhiên) và hiện rõ chữ, vì hệ thống không gửi email.

Các màn Cơ cấu đội nhóm, Dự án, Kho tài liệu, Kịch bản & chân dung khách, Khung
đánh giá, Cấu hình chung và Nhật ký hệ thống cũng chạy thật: trang server đọc bằng
`adminGet` ([`lib/admin.server.ts`](lib/admin.server.ts)), thao tác ghi qua server
action trong [`app/actions/admin.ts`](app/actions/admin.ts), kiểu dữ liệu ở
[`lib/admin.ts`](lib/admin.ts). Hộp thoại, nút và ô nhập dùng chung ở
[`components/app/admin/form.tsx`](components/app/admin/form.tsx). Tổng quan và Chất lượng
chấm điểm đọc phiên, điểm và lần duyệt đã lưu của công ty.

### Khu vực trưởng nhóm

Tám màn lead đọc/ghi backend thật (`/api/v1/lead/*`): bảng điều khiển, hàng đợi
duyệt, thẩm định phiên (`?session=<id>`, mặc định mục cũ nhất trong hàng đợi), góp
ý & chỉnh điểm, nhân sự, bản đồ năng lực, giao bài (`?trainee=<id>` mở sẵn hộp
thoại), chứng nhận. Thao tác ghi ở [`app/actions/lead.ts`](app/actions/lead.ts),
dùng chung [`lib/write.server.ts`](lib/write.server.ts) với admin; trang server đọc
bằng [`lib/page-data.server.ts`](lib/page-data.server.ts); kiểu dữ liệu ở
[`lib/lead.ts`](lib/lead.ts), nhãn trục ở [`lib/axes.ts`](lib/axes.ts). Phiên luyện
được lưu trong DB từ phòng luyện tập và phòng gọi. Dữ liệu mẫu chỉ được tạo khi
chạy seed demo (`python -m backend.db.demo_seed`). Mục «Điểm nghẽn của đội» đã được gỡ.

### Khu vực sale tập sự

Các màn trainee đọc/ghi backend thật (`/api/v1/trainee/*`, chỉ dữ liệu của chính
người đăng nhập): bảng điều khiển, lộ trình (đánh dấu bài học), tài liệu sản phẩm
(trang đọc `/trainee/tai-lieu/[project]/[doc]`, đánh dấu đã đọc), kho kịch bản,
báo cáo phiên (`?session=<id>`, khiếu nại điểm), lịch sử & tiến bộ, góp ý của
trưởng nhóm (đã đọc), chứng nhận. Thao tác ghi ở
[`app/actions/trainee.ts`](app/actions/trainee.ts), kiểu dữ liệu ở
[`lib/trainee.ts`](lib/trainee.ts). Văn bản tài liệu hiển thị bằng
[`DocText`](components/app/trainee/DocText.tsx) (Markdown tối giản, không thêm thư viện).
Phòng luyện tin nhắn / gọi thoại vẫn dùng kịch bản mẫu (cần AI).

[`lib/app-nav.ts`](lib/app-nav.ts) là **nguồn duy nhất** cho phần này. Sidebar,
tiêu đề tab, tiêu đề trang con và danh sách "cùng nhóm" đều đọc từ đó — thêm
một mục là thêm một dòng, không phải sửa bốn chỗ.

Mỗi vai trò có một trang bảng điều khiển dựng thật (thẻ số liệu, thanh điểm bốn
trục, danh sách việc cần xử lý) kèm nhãn **"Số liệu minh hoạ"** vì chưa nối dữ
liệu. Các mục còn lại dùng chung một route catch-all `[...slug]` render màn hình
"đang dựng" — nhờ vậy cả 30 mục đều bấm được mà không cần 30 file.

Khi dựng màn hình thật cho một mục, tạo file riêng cho đúng đường dẫn đó; catch-all
sẽ tự nhường chỗ vì route tĩnh được ưu tiên hơn.

### Trạng thái từng màn hình

| Vai trò | Đã dựng | Còn là màn tạm |
| --- | --- | --- |
| Quản trị | **10/10** | — |
| Trưởng nhóm | **11/11** | — |
| Sale tập sự | **10/10** | — |

Cả 31 màn đều đã dựng, không còn màn tạm nào. Route catch-all `[...slug]` vẫn
giữ lại làm lưới an toàn cho mục nào thêm vào sidebar về sau.

Kho tài liệu admin tải file lên qua route
[`/api/admin-documents`](app/api/admin-documents/[[...path]]/route.ts) (không qua server
action vì giới hạn body 1 MB); phần chuyển tiếp dùng chung với lead ở
[`lib/document-proxy.server.ts`](lib/document-proxy.server.ts).

### Hai phòng luyện

Route `/trainee/phong-luyen` chọn chat hoặc voice qua `mode`; `/trainee/phong-goi`
chuyển về `mode=voice`. Hai phòng dùng chung `PracticePage.tsx` để tải catalog
backend, giữ dự án/persona/bài luyện và `practice_mode` khi chọn hình thức luyện.
`PersonaPicker.tsx` dùng chung cho hai phòng:
bốn lựa chọn nhanh + khách ngẫu nhiên, ba ô phong cách/ý định/mối quan tâm,
một hồ sơ xem trước. 36 tổ hợp được ghép qua các ô chọn;
persona cũ nằm trong ô riêng. Catalog trả đặc điểm công khai và tọa độ ma trận,
không trả mục tiêu thầm kín. Chọn khách vẫn gửi persona ID thật và khóa khi mở phiên.
`PracticeRoom.tsx` giữ UI chat;
`CallRoom.tsx` gồm chuẩn bị → đang gọi → tổng kết:
video khách + camera Sale thu nhỏ, transcript/mục tiêu ở phải, thanh điều khiển
cố định dưới. Tờ phao mặc định đóng và cuộn riêng. CSS ở `app/call-room.css`
dùng design token chung; không trộn nền tối cũ với component sáng. Phòng gọi dùng
ngày hiện tại và giữ guided/solo đã chọn. Khi thiết bị sẵn sàng, tạo phiên ngay;
không đặt timer phụ thuộc object `useMic` vì mức âm cập nhật khoảng 18 lần/giây
sẽ liên tục hủy timer. Phiên Sale mở lời trước tải avatar nền, không khóa micro.
`/api/practice-chat/*` giữ khóa server, kiểm bearer/tenant và ghi phiên,
lượt nói trong DB. `channel` là chat hoặc voice, không cần migration.

Khách mở lời/trả lời bằng LLM theo persona đã ghim, có chỉ thị tiếng Việt. Mỗi lượt
chỉ gọi khách AI: khách đối chiếu lời sale với «tờ phao» thông số dự án nạp lúc mở
phiên và vặn lại ngay khi lệch; tờ phao không nhắc tới thì không được nói sale sai.
Phản hồi lượt không còn `fact_check`. Fact-check có trích dẫn và chấm điểm (4 trục +
điểm từng lượt) chạy nền sau khi kết thúc; `/end` trả `scoring_status=pending`,
báo cáo phiên hiện «Đang đối chiếu…» và tự tải lại tới khi có kết quả. Catalog DB đã bổ sung 36 tổ hợp từ cùng bộ sinh
`scenario.personas` của xưởng lead, dùng chung cho hai phòng và giữ persona cũ.
Mỗi lựa chọn có mô tả/cách nói/ý định/mối quan tâm đưa vào prompt và chụp lại
trong phiên. Hội thoại đi theo cây kịch bản đã ghim và trả gợi ý nút hiện tại cho
guided; solo không hiện gợi ý. Mức trợ giúp được lưu cùng lượt nói; chấm 4 trục
chạy ở hậu kiểm, không thêm bước chấm điểm vào đường hội thoại trực tiếp.

`CallRoom.tsx` thu audio tối đa 60 giây, đo mức micro bằng `useMic`;
thả nút nói tự gửi đi nhận dạng giọng nói rồi chuyển bản nhận dạng vào LLM khách.
Màn chuẩn bị kiểm cấu hình ElevenLabs mỗi 10 giây và khóa bắt đầu khi chưa
`san_sang`. Đặt `ELEVENLABS_API_KEY` có quyền Speech to Text trong môi trường
backend rồi khởi động lại backend. Chỉ dùng ElevenLabs, không có nút bật dịch vụ.
ASR lỗi giữ audio để thử lại, không tạo lượt giả. LLM lỗi giữ bản nhận dạng
và số lượt để gửi lại an toàn. Chỉ hiện tổng kết sau khi backend lưu kết thúc.
`lib/practice-voice.ts` dùng lại cho nhận dạng, chọn giọng Việt và chia lời dài.
Phát đúng lời khách AI qua giọng trình duyệt có mã `vi` hoặc proxy TTS;
không dùng giọng mặc định tiếng Anh. Có nghe lại/dừng, chia lời dài theo
giới hạn TTS 800 ký tự và giải phóng micro/audio khi rời trang. Câu khách chỉ thêm
vào transcript khi onstart (giọng trình duyệt), playing (audio) hoặc started
(DH_live), không hiện trong lúc tải TTS. Lỗi giọng trước khi phát có nút thử lại;
phát lại không thêm dòng trùng. Giọng khách được khởi động trước khi lưu media nền.
Audio chưa lưu object storage; cần cấu hình ASR/TTS. Các proxy vẫn khóa
production khi dùng auth demo. Đã bỏ khối «Giọng và tính cách khách» cùng các
preset vùng giọng/tốc độ/cắt lời. Phát ở tốc độ bình thường; TTS backend chọn
nam/nữ theo xưng hô persona. Giọng trình duyệt chỉ bảo đảm tiếng Việt, chưa
bảo đảm đúng vùng/giới tính. Lượt thu tối đa 60 giây, không tự cắt sau 7/12 giây
hay ghi khách chen ngang giả; vẫn đếm sale chen vào lúc khách đang phát lời.
Chưa streaming hoặc khách chủ động ngắt thu âm theo persona.
Chuyển tab mở phòng khác, không chuyển phiên đang dở sang kênh khác.

Trang gọi thoại có thông báo xử lý hình ảnh và checkbox đồng ý mặc định bỏ chọn
mỗi lần mở trang. Chưa đồng ý thì không mở camera (kể cả đã nhớ tùy chọn bật từ trước)
và không bắt đầu gọi. Sau khi đồng ý, camera vẫn tùy chọn; bỏ chọn khi chuẩn bị sẽ
dừng camera, kể cả stream được cấp quyền muộn. Đồng ý được lưu theo phiên ở backend.
Trình duyệt chụp JPEG tối đa 320 px khi Sale nói, khoảng 2 khung/giây và tối đa
60 khung/lượt, rồi gửi tới `/api/voice/vision` qua proxy đã xác thực. Khung hình
được lưu tạm trong object storage. Sau cuộc gọi, MediaPipe Face Landmarker chạy
trên CPU server, lưu chỉ số/ghi chú rồi dọn ảnh; không dùng kết quả camera để chấm điểm.
Model ở `models/face_landmarker.task`; frontend không tải model hoặc chạy Web Worker.
Camera cần HTTPS/localhost; backend cần MediaPipe Python và object storage sẵn sàng.
Xem [vision-mediapipe.md](../../docs/architecture/vision-mediapipe.md).

Hai phòng dùng **DH_live_mini** (`CustomerFace.tsx`, `lib/dh-live.ts`,
`lib/use-dh-live.ts`). Model WebAssembly, video mẫu và dữ liệu avatar được
phục vụ từ `public/dh-live/`, chạy trong iframe cùng origin. Không cần key,
PyTorch hay GPU NVIDIA mạnh cho phần avatar. Vẫn cần WebGL2 và HTTPS/localhost.
Chat/LLM/TTS/ASR giữ dịch vụ hiện tại và chi phí riêng. Simli, API token, cấu hình
và dependency LiveKit đã gỡ; chỉ còn DH_live. Kết nối avatar có receipt backend
và heartbeat quan sát, không tính phí từ thời gian client tự khai.

Giọng TTS thật của DealMind được giải mã/resample thành WAV PCM16 mono 16 kHz,
chuyển bằng `postMessage` sang renderer để đồng bộ môi và phát Web Audio.
WASM bước miệng 40 ms mỗi lần gọi; renderer bắt kịp đồng hồ tiếng đang ra loa
(`getOutputTimestamp`) thay vì một bước mỗi khung vẽ, nên vẽ dưới 25 FPS không làm miệng trễ
([đo trước/sau](../../docs/eval/avatar-lipsync.md)). Gỡ iframe giữa cuộc gọi chuyển ngay sang audio thường.
Kiểm origin, nguồn iframe, mã kết nối và mã câu; không gửi micro/camera,
API key hoặc nội dung chat tới dịch vụ DH_live. Cắt lời dừng cả tiếng lẫn môi;
dừng/rời trang huỷ fetch, gỡ listener và unload iframe để giải phóng model.
Phòng gọi dự phòng giọng nói khi avatar lỗi; chat vẫn đọc và trả lời bằng chữ.
Nếu trình duyệt chặn autoplay, bấm **Bật âm thanh** trong khung khách.

Mẫu nam/nữ chọn theo xưng hô persona. Khách nam hiện dùng clip mới do chủ máy cung cấp,
khách nữ dùng `gemini_generated_video_4ad66e78.mp4` do chủ máy cung cấp, xử lý
cả cặp video/landmark với nền gốc và bỏ audio nguồn. Chỉ tải model
và một mẫu; chọn "Gọi video" thì tải sẵn vào cache trong lúc kiểm tra thiết bị, không chờ.
Không có giới hạn phút API cho renderer local.
Upstream ghim tại commit `4467e97cd97194c2c54762043cf121c6d313db12`,
nguồn và điều khoản ở `public/dh-live/NOTICE.md` / `UPSTREAM_README.md`.
Theo yêu cầu chủ máy, renderer ghép lại vùng logo MatesX từ pixel video gốc
(64×18 tại x=100, y=138 trong crop model 184px); phần miệng còn lại giữ kết quả
model. WASM và dữ liệu authorization không đổi; đây là thay đổi hiển thị local,
không phải giấy phép từ MatesX. Kiểm lại vùng ghép khi nâng model. Điều khoản
upstream cho avatar web/thương mại: https://www.matesx.com/authorized.html.
Emscripten cần `unsafe-eval` trong CSP riêng của trang renderer, không đổi CSP
của app. Patch nhỏ ở scheduler dùng timer tính theo thời gian xử lý và dừng
render tab ẩn; tránh RAF bị giảm nhịp do cửa sổ Chrome bị che trên Windows.

### Thay bằng khuôn mặt riêng

Cần một video nhìn thẳng, ánh sáng ổn định, miệng thư giãn; ảnh đơn lẻ chưa
có luồng chuyển đổi trong DealMind. Chuẩn bị avatar một lần bằng công cụ
[DH_live upstream](https://github.com/kleinlee/DH_live/tree/4467e97cd97194c2c54762043cf121c6d313db12)
trong môi trường Python riêng (không cài dependency của nó vào backend):

```powershell
# Trong checkout DH_live, sau khi cài requirements và checkpoint theo README upstream.
# Có thể dùng PyTorch CPU; bước chuẩn bị sẽ chậm hơn, không nằm trong mỗi lượt chat.
python data_preparation_mini.py video_data/me/video.mp4 video_data/me --resize
python data_preparation_web.py video_data/me
```

Thay **cả cặp** `01.mp4` và `combined_data.json.gz` từ `video_data/me/assets/`
vào `public/dh-live/assets/` (nam) hoặc `assets2/` (nữ), rồi build lại frontend.
Không sửa/loại bỏ dữ liệu cấp phép. Asset nằm trong `public/`, ai biết URL đều
có thể tải; chỉ đưa khuôn mặt bạn cho phép phân phối vào đây.
`bridge.js` hiện giữ nền gốc cho cả khách nam (`assets/`) và khách nữ (`assets2/`).
Nếu thay mẫu, chỉnh `CONFIG.chromaKeyEnabled` tương ứng.
Mẫu nam hiện dùng clip biểu cảm liên tục mô tả bên dưới. Khi thay cặp asset,
tăng phiên bản URL trong `bridge.js` để tránh dùng video/keypoint cũ từ cache.
Nếu thay clip biểu cảm, phải hiệu chỉnh `CONFIG.expressionFrames` trong `MiniLive2.js`.
Bản sao mẫu nam upstream ở `.tmp/dh-live-personal/original-male-assets/`;
mẫu camera trước đây ở `.tmp/dh-live-expressions/previous-male/` (Git ignored).

### Năm biểu cảm trong phòng gọi

Trong phòng **Gọi thoại**, khách nam tự đổi biểu cảm theo nội dung hội thoại;
không còn nút xem thử. Khách nữ giữ mẫu hiện tại.

Backend yêu cầu LLM khách trả JSON gồm `text` và `expression` trong chính lời gọi
tạo phản hồi hiện có: `neutral` (bình thường), `interested` (hứng thú khi tư vấn
có căn cứ/phù hợp nhu cầu), `confused` (bối rối khi giải thích khó hiểu), `skeptical`
(hoài nghi khi hứa quá mức/né câu hỏi/mâu thuẫn tài liệu), `angry` (tức giận).
Sale trực tiếp xúc phạm/đe doạ hoặc
cư xử thiếu chuyên nghiệp, thiếu tôn trọng (quát nạt, coi thường, gạt câu hỏi,
ép ký/cọc bằng thái độ khinh miệt) thì khách tức giận dù không có từ tục.
Ấp úng/thiếu thông tin nhưng lịch sự không tự động gây angry.
LLM xét lịch sử/persona, giữ cảm xúc còn hợp lý và ngữ cảnh kể lại, phủ định, xin lỗi để tránh chỉ
dò từ khoá. Phòng gọi gửi `customer.expression` sang avatar trước khi phát TTS.
Chuyển cảm xúc sau khi ASR nhận lời và LLM trả kết quả, chưa phản ứng trong
lúc sale đang nói. Chất lượng phụ thuộc bản chép lời và phán đoán LLM.

Backend chỉ lưu lời thoại vào `SessionTurn.text`; biểu cảm được lưu theo
turn_no trong `PracticeSession.settings.customer_expressions` cùng transaction,
để retry nhận đúng kết quả cũ mà không gọi model thêm. JSON/model output sai
bị từ chối trước khi ghi lượt. Phiên/API cũ thiếu biểu cảm mặc định neutral.
Không đổi schema DB, dịch vụ TTS hoặc cách chấm điểm. Phòng chat nhận metadata
qua API nhưng hiện chưa dùng metadata đó để đổi khuôn mặt.

Cặp `public/dh-live/assets/{01.mp4,combined_data.json.gz}` được chuẩn bị
local bằng CPU từ 0–7,1 giây của `gemini_generated_video_b403f462.mp4` chủ máy
cung cấp. Video đầu ra 720×404/25 FPS, 178 keypoint và 356 frame xuôi/ngược,
14,24 giây, không audio, cả cặp khoảng 0,890 MB. Cặp avatar trước khi thay nằm ở
`.tmp/dh-live-multi/previous-male/` (Git ignored).
Giữ dữ liệu cấp phép và dấu có sẵn trong clip nguồn.

`CustomerAvatar.setExpression` gửi một trong năm mục tiêu sang renderer,
giữ nguyên iframe/model/phiên backend và âm thanh. Renderer seek thẳng vào đoạn
giữ biểu cảm, giữ canvas cũ khi seek, sau đó crossfade 200 ms để không chạy qua
các biểu cảm không liên quan. Mỗi đoạn lặp xuôi/ngược bằng các pose tương ứng:
neutral 0–15, interested 32–54, confused 72–88, skeptical 104–129, angry 145–172
(frame gốc ở 25 FPS). Cùng biểu cảm không khởi động lại vòng lặp; đổi mục tiêu
trong lúc seek dùng mục tiêu mới nhất. Đây vẫn là video quay sẵn; có thể thấy
chuyển động lặp hoặc bóng chồng ngắn khi chuyển nét vì clip có chuyển động đầu.
Khách nữ bỏ qua lệnh biểu cảm.

Kiểm thử liên quan: `node tests/dh-live.test.mjs`, `node tests/call-room.test.mjs`,
`node tests/practice-chat.test.mjs`; `npm run typecheck -- --incremental false`
và `npm run build`.

Bổ sung 36 tổ hợp cho tenant qua service admin (có audit, không tạo trùng hay
ghi đè persona đã sửa/vô hiệu hóa); seed demo cũng gọi cùng hàm:

```powershell
# Chạy từ thư mục gốc repo
$env:PYTHONPATH = "src"
./.venv/Scripts/python.exe -m backend.db.seed_persona_matrix --tenant DEMO --admin-email admin@dealmind.vn
```

36 tổ hợp là 4 phong cách × 3 ý định mua × 3 mối quan tâm. Tính cách hiện được
LLM diễn theo prompt; chưa chuyển luật hỏi lại/khóa chủ đề/chốt theo cây từ xưởng.

### Xưởng kịch bản của trưởng nhóm

Trang **Tài liệu dự án** (`/lead/tai-lieu`) cho lead chọn dự án đang hoạt động,
tải PDF có chữ/TXT/Markdown (10 MB), kiểm tra/sửa văn bản, đặt phiên bản và
ngày hiệu lực rồi lưu. API `/api/project-documents/*` giữ bearer ở server;
backend kiểm lead/tenant, lưu DB/audit; văn bản đã duyệt và file gốc nằm trong
MinIO (tải lại file gốc bằng nút «Tải file gốc»).
Worker lập chỉ mục nền vào cùng `doc_chunks` của fact-check; chuyển trang vẫn
xử lý. Trang poll trạng thái, cho thử lại lỗi; restart báo gián đoạn để thử lại.
PDF scan cần OCR trước.

Chọn các tài liệu ready/còn hiệu lực rồi bấm **Sinh cây từ tài liệu đã chọn**.
Xưởng nhận nguồn DB theo dự án/ngày (không tự nạp demo), nội dung chỉ đọc để
giữ cùng nguồn fact-check. Đổi bộ tài liệu phải trích claim lại; cây cũ vẫn xem được.
Không chọn riêng tài liệu thì dùng toàn bộ tài liệu ready có embedding hiện hành
và còn hiệu lực của dự án. Đặt ngày hiệu lực rõ ràng khi chính sách thay phiên bản.

[`ScenarioStudio.tsx`](components/app/lead/ScenarioStudio.tsx) dùng editor React tại
`components/app/lead/scenario-editor/` cho `/lead/kich-ban/xuong`. Modal tạo cây thủ
công hoặc từ tài liệu; canvas cho kéo/thêm/sửa/nhân bản/xóa bước, nối và sửa nhánh,
mở rộng lời thoại, hoàn tác/làm lại và tự sắp xếp. Logic sinh AI và cổng đo vẫn ở backend.

[`app/api/scenario-studio/[[...path]]/route.ts`](app/api/scenario-studio/[[...path]]/route.ts)
chuyển các lời gọi editor tới backend; vẫn phục vụ HTML legacy khi cần.
Mỗi request kiểm cookie và phiên còn hiệu lực qua `/api/v1/auth/me`, chỉ cho lead;
POST kiểm origin; endpoint được giới hạn bằng danh sách đường dẫn. Tên người
duyệt lấy từ tài khoản backend, không tin tên gửi từ trình duyệt. Proxy giữ nguyên
mã lỗi và nội dung lỗi từ backend; không cache.

Chức năng gồm đọc tài liệu đã chọn, trích/duyệt claim, sinh cây và tự sửa, xem nút/nhánh
và thu phóng, 16 chỉ số cổng đo, duyệt phiên bản, đọc kho và tự nạp cây đã lưu,
đọc câu khách/sale tại từng nút. **Lưu nháp** gọi POST `/store/projects/{pid}/trees`,
ghi phiên bản mới cùng vị trí vào kho server, giữ nguyên các bản đã duyệt. **Kho cây
kịch bản** liệt kê và mở mọi cây/phiên bản của dự án. ID kho lấy từ `studio_id` trong
catalog tài liệu, không dùng trực tiếp ID dự án ứng dụng. Cây, báo cáo và duyệt lưu trong
`data/scenario/`, chưa dùng bảng ứng dụng PostgreSQL.
Editor dùng design token của Next.js và theo theme chung. Canvas giữ chiều cao trong
viewport và bắt wheel với `passive: false` để zoom không cuộn trang.
Dữ kiện, cổng đo, xem trước và duyệt có các hộp riêng trên thanh công cụ.
Modal sinh AI gọi `POST /build/jobs`,
nhận 202 rồi theo dõi `GET /build/jobs/{studio_id}` mỗi 2,5 giây khi tác vụ còn chạy.
Backend ghim snapshot đầu vào, chặn tác vụ trùng cho cùng dự án và lưu cây cùng
báo cáo trước khi báo hoàn tất. Chuyển trang không hủy tác vụ; khi quay lại,
trang nạp cây trong kho và trạng thái tác vụ mới nhất, giữ quyết định duyệt đã lưu.
Tác vụ tenant lưu PostgreSQL; tác vụ demo ẩn danh vẫn ở bộ nhớ backend dev và mất
khi khởi động lại. Cây/báo cáo đã lưu vẫn còn trên đĩa.
Sale luyện tập ở hai phòng riêng. Xưởng lead chỉ dựng,
kiểm tra và duyệt kịch bản; proxy không mở endpoint coach/voice và editor
không xin quyền micro/autoplay. API coach/voice backend vẫn phục vụ các
caller khác.

Nguồn DB và cây sinh từ đó có namespace tenant, kiểm bearer lead cả khi gọi API
backend trực tiếp; kho demo legacy vẫn dùng chung. Proxy vẫn bị khoá trong
production, tích hợp xưởng dành cho môi trường thử nghiệm. AI cần model backend
đã cấu hình; dữ liệu seed vẫn là dự án giả lập.

Kiểm thử: `node --test tests/scenario-editor.test.mjs tests/scenario-studio.test.mjs tests/project-documents.test.mjs`
tại `src/frontend`; backend: `PYTHONPATH=src python -m pytest tests/test_scenario_drafts.py tests/test_scenario_api.py tests/test_api/test_project_documents.py`.

### Dữ liệu mẫu dùng chung

[`lib/demo/org.ts`](lib/demo/org.ts) giữ cơ cấu tổ chức (hai nhóm, trưởng nhóm,
quản trị, điểm bốn trục từng người) và [`lib/demo/sessions.ts`](lib/demo/sessions.ts)
giữ hàng đợi duyệt cùng một phiên mẫu đầy đủ transcript.

Mọi con số hiển thị đều **tính ra từ đó**, không hard-code. Nhờ vậy quân số,
điểm trung bình, tiến độ chứng nhận và số phiên chờ duyệt luôn khớp nhau giữa
màn quản trị và màn trưởng nhóm. Sửa một người trong `org.ts` là cả chín màn
cùng đổi theo.

Khi nối API thật, thay hai file này bằng lời gọi dữ liệu — phần hiển thị và các
hàm tính (`score`, `avgAxes`, `weakestAxis`) giữ nguyên.

### Cách nó hoạt động

- `lib/roles.ts` — vai trò và khu vực tương ứng. An toàn để import ở mọi nơi.
- `app/actions/auth.ts` — server action `login` / `logout`. Gọi
  `/api/v1/auth/*` của backend từ phía server (trình duyệt không gọi backend
  trực tiếp), kiểm hình dạng phản hồi rồi đặt cookie `httpOnly` +
  `sameSite=lax`, hết hạn cùng lúc với phiên ở backend (mặc định 8 tiếng).
  Đăng xuất thu hồi token ở backend rồi mới xoá cookie.
- `lib/session.ts` — ký và đọc cookie phiên bằng HMAC-SHA256 qua Web Crypto
  (chạy được cả trên Edge của middleware lẫn Node). Cookie mang tên, vai trò và
  token backend; gọi API backend thì lấy `session.token` làm `Bearer`.
- `lib/auth.ts` — chỉ còn danh sách tài khoản dùng thử để hiện trên trang đăng
  nhập; phải khớp `DEMO_USERS` trong `src/backend/db/seed.py`.
- `middleware.ts` — chặn `/trainee`, `/lead`, `/admin`. Chưa đăng nhập thì đẩy
  về `/login?next=…`; đăng nhập rồi mà đi lạc sang khu vực vai trò khác thì
  đưa về đúng khu vực của mình.

Cookie có chữ ký nên sửa tay `role` thành `admin` sẽ bị từ chối. Mật khẩu kiểm
ở backend (băm scrypt), phiên lưu trong bảng `auth_sessions`.

Giới hạn hiện tại:

- Middleware tin cookie đã ký, không hỏi backend mỗi request. Bù lại, layout
  `app/(app)/layout.tsx` hỏi `/api/v1/auth/me` mỗi lần tải trang: token bị thu
  hồi (bị khoá, đặt lại mật khẩu) hoặc vai trò/email đã đổi thì chuyển qua
  `/api/auth/expired` để xoá cookie rồi về `/login?expired=1`. Chuyển trang
  phía client trong cùng layout không kích hoạt lần kiểm này.
- Chưa khoá tài khoản sau nhiều lần sai, chưa có quên mật khẩu, refresh token.
- Khối "Tài khoản dùng thử" trên trang đăng nhập hiện mật khẩu công khai — xoá
  cùng `lib/auth.ts` khi không còn chạy demo, và đặt `AUTH_SECRET` trước khi mở
  ra ngoài localhost.

## Trước khi lên production

Điền [`lib/site.ts`](lib/site.ts): `email`, `phone`, `bookingUrl`. Trường nào để
trống thì nút tương ứng tự ẩn, nên trang không bao giờ hiện nút bấm không có tác
dụng. Khi cả ba đều trống, khối CTA hiện một dòng nhắc thay cho nút.

## Giọng nội dung

Đây là trang bán hàng cho khách doanh nghiệp, **không phải tài liệu nội bộ**.
Không đưa lên giao diện: mã đề tài, tên khoá học, mã tính năng nội bộ, tên
công nghệ (LangGraph, ChromaDB, FastAPI...), mốc sprint, hay ngôn ngữ tự phê
bình kiểu "thứ nhóm chưa chứng minh được".

Nói theo lợi ích và nghiệp vụ: sale được gì, trưởng nhóm đỡ việc gì, giám đốc
biết thêm điều gì. Số liệu cam kết thì giữ nguyên và nói rõ cách đo — đó là
điểm bán hàng, không phải khoe kỹ thuật.

Nguồn nội dung gốc: [`docs/product/prd.md`](../../docs/product/prd.md) và
[`docs/product/brief.md`](../../docs/product/brief.md).


## Quản trị nền tảng

`admin` dùng `/admin/cong-ty` (hồ sơ, vòng đời, quota, onboarding, thanh toán),
`/admin/su-dung`, `/admin/goi-dich-vu`, `/admin/van-hanh`, `/admin/nhat-ky`,
`/admin/thong-bao`, `/admin/quan-tri-vien` (owner), `/admin/ai-tracing` và
`/admin/ai-tracing/<trace UUID>` (owner/support). AI Tracing chỉ hiển thị metadata,
lọc công ty/phiên/request ID/trạng thái/ngày; không chuyển key LangSmith ra trình duyệt.
Các trang đọc API backend qua
server; quyền ghi owner/support/billing/viewer vẫn được kiểm ở backend.
`/<khu-vuc>/bao-mat` cho mật khẩu và phiên cá nhân; `/activate` nhận liên kết
kích hoạt một lần. Xem [hướng dẫn vận hành](../../docs/operations/platform-admin.md).


`NotificationProvider` trong app layout truyền danh sách thông báo từ API server xuống
`PageNotifications` ở hàng tiêu đề của `PageShell`, các trang riêng và tab luyện tập.
Không thêm toolbar/banner riêng. `NotificationBell` gọi BFF `GET /api/notices` khi mở,
focus/quay lại tab và mỗi 60 giây lúc tab hiển thị; bearer token chỉ ở server, backend
suy ra tenant từ phiên. Trạng thái đọc lưu DB theo user/tenant, POST đánh dấu từng mục
hoặc tất cả; chỉ đổi trạng thái sau backend thành công và đồng bộ sau làm mới. Panel hỗ trợ Escape/trả focus, đóng ngoài, reduced motion,
rỗng/lỗi/tải lại. Khi thêm trang không dùng `PageShell`, đặt `PageNotifications` cạnh tiêu đề.

Chuông có hai tab **Thông báo cá nhân** (`/api/notifications`, proxy API cùng tên) và
**Thông báo hệ thống** (`/api/notices`, giữ PlatformNotice/NoticeRead). Badge cá nhân
là tổng chưa đọc từ backend, không chỉ trang đầu 20 mục; có nút tải thêm bằng offset.
Click cá nhân lưu trạng thái đọc thành công rồi điều hướng Next router tới đường dẫn
trong khu vực ứng dụng; lỗi lưu giữ thông báo chưa đọc và hiển thị lỗi. Thời gian tương
đối tiếng Việt, icon theo category, màu dùng design token hiện có. Hai nguồn tải song
song, lỗi một tab không làm mất dữ liệu tab kia; AbortController hủy lượt tải cũ.
Chuông làm mới khi mount để tránh snapshot app layout cũ sau khi điều hướng phía client.


Platform vận hành có tra request ID, lịch sử job, kết nối DH_live và lịch sử kiểm
xác thực provider. Thống kê thông báo lấy backend; quota dùng cùng snapshot ở
trang tổng quan công ty và chi tiết công ty platform. STT/TTS production yêu cầu
phiên sale thật và `session_id` đang luyện; BFF giữ token, kiểm origin và truyền
request ID. Voice readiness truyền Bearer; không cần cờ mở demo cho STT/TTS.
