# Trạng thái dự án

> Cập nhật gần nhất: 2026-10-18. Đây là nguồn sự thật về mức độ triển khai, không
> phải danh sách tính năng mong muốn.

> **Nghiệm thu xưởng → trainee trước khi gộp rubric (2026-10-17): chưa đạt.**
> Khi kiểm tra trên nhánh Xưởng, HTTP `GET /api/v1/trainee/catalog` trả 500: schema chỉ nhận 4 mã trục cố định,
> trong khi rubric đang dùng có 6 mã tiêu chí tùy chỉnh. Kiểm tra công bố cây nháp
> mới nhất và mở chat/voice trên DB thật trong giao dịch rollback đạt (đúng 22 nút,
> 39 nhánh và snapshot); chưa chạy hội thoại AI/âm thanh/chấm điểm mới xuyên suốt.
> Bản công bố cũ giữ nguyên, không còn phiên/bản thử sau rollback; không sửa code.
> Bằng chứng: [scenario_trainee_e2e_20261017.json](../eval/results/scenario_trainee_e2e_20261017.json).
> Bản merge đã có schema rubric động; chưa nghiệm thu lại luồng xưởng → trainee trên bản merge.

## Đã hoạt động

### Bổ sung bằng chứng AI Logs (2026-10-18)

- Chụp bổ sung ảnh trace production lịch sử đang thiếu; ảnh được kiểm không có
  con trỏ trong vùng chụp. Giữ bản xuất metadata cũ, không viết lại log lịch sử.
- [Năm trace mẫu đầy đủ](../eval/TRACE_EXAMPLES.md) chạy lúc 17:47 UTC+7:
  20 observation, input/retrieval/LLM/output được đọc lại từ Langfuse Cloud.
  Dùng fixture công khai, model `gpt-4.1-mini` và embedding OpenAI ở local/test;
  có usage local/log cloud mới theo phê duyệt 0,11 USD. Accounting 0,00408402 USD.
- 4/5 ca khớp ground truth. Ca nhận định chủ quan trả NOT_FOUND thay vì UNVERIFIABLE,
  giữ nguyên để nêu giới hạn, chưa sửa logic. Không phải E2E HTTP/chat/voice hoặc
  nghiệm thu production. Không đổi `.env` hay cơ chế `metadata_only_v1` của ứng dụng.
- Gộp đối chiếu của năm receipt vào `case_results` trong manifest; thư mục bằng chứng
  còn năm trace JSON và một manifest. Input/output cùng hash năm export giữ nguyên;
  script thu trace dùng một lần đã gỡ theo yêu cầu, giữ hash bản đã chạy để lưu vết.

### Dọn file không còn dùng (2026-10-18)

- Xóa 35 file đã kiểm tra tham chiếu, khoảng 28,2 MiB: app Vite mẫu độc lập,
  `index.html` ở root, bundle MediaPipe JS/WASM cũ, hai ảnh không dùng,
  `BackendStatus`, `DocumentClaimsModal`, tool mẫu không được graph gọi và log lỗi cũ.
- Chuyển bốn kế hoạch/báo cáo sang `docs/archive/`, giữ nội dung và sửa liên kết.
  [Khung README](archive/README_boilerplate.md) cũng được lưu trữ vì tài liệu khóa học
  vẫn dùng; không xóa mất mẫu. Các checklist lịch sử không phải xác nhận hoàn tất.
- Đối chiếu SHA-256: code đang dùng, cấu hình, test, migration, model server,
  avatar và hồ sơ nộp bài không đổi. Giữ `/live`, `/scenario`, agent mẫu đang có API
  gọi và logo hiện hành. Chỉ dọn thêm 9 log kiểm thử local cũ không bị giữ mở;
  giữ môi trường Python, cache chạy và cấu hình/hướng dẫn Antigravity.
- Sau dọn: 250 test frontend, 50 test backend (gồm model Face Landmarker CPU,
  camera persistence, agent, trang legacy và API kịch bản), Ruff, typecheck và
  production build 57 trang đạt. Kiểm 161 đích liên kết trong tài liệu đã chuyển/sửa:
  không phát sinh link hỏng; còn 5 link hỏng có từ baseline (ảnh UI tham chiếu và
  tài liệu frontend cũ), chưa sửa ngoài phạm vi. Pytest đạt nhưng xuất telemetry
  khi tắt có log timeout. Chưa nghiệm thu lại micro/camera thật, hội thoại AI trả phí
  hoặc production; không deploy.

### Hồ sơ nộp bài và kiểm tra chỉ đọc (2026-10-18)

- [Checklist 10 deliverable](SUBMISSION.md) liên kết README, sơ đồ, journal hồi cứu,
  worklog và [396 commit của baseline dev](worklog.md); đã bổ sung link
  [slide](https://drive.google.com/file/d/1EXVKb9n4zzRtxbBkwIHOOZq__lyphCEN/view?usp=drive_link)
  và [video demo cuối](https://drive.google.com/file/d/1zWIXLOQyioyK6RrsIs7gaOibXcxbn_zm/view?usp=drive_link)
  do nhóm cung cấp vào README, checklist và tài liệu thuyết trình.
  Journal dựng lại từ Git và chứng từ, không phải nhật ký ghi tại thời điểm phát triển.
- Trang chủ, `/api/ping`, `/api/ready` trên `https://dealmind.nvtai24.cloud` đều trả
  200 lúc 09:52 UTC+7 ngày 18/10. Frontend/backend trả revision `f3674c1`, khác
  baseline local `7c99934`; không suy các sửa local đã deploy. Đây chỉ là kiểm HTTP,
  không chạy lại nghiệp vụ có đăng nhập, thiết bị hay benchmark.
  [Chứng từ](../eval/results/submission_live_url_20261018.json).
- Đọc Langfuse Cloud thật và [xuất 3 observation của 1 trace DEMO](../eval/results/langfuse_demo_metadata_20261018.json),
  chỉ metadata kỹ thuật, không prompt/phản hồi/credential. [AI Logs](../eval/AI_LOGS.md)
  giải thích scope và liên kết log lịch sử; không dựng lại ảnh smoke bị mất.
  Không gọi AI trả phí mới, đổi cấu hình/tài khoản hoặc triển khai trong đợt hồ sơ.
- Kiểm tra hồ sơ: 235 liên kết Markdown nội bộ hợp lệ trong các tài liệu đã sửa/thêm; đối chiếu 396 dòng commit,
  JSON Live URL và scope/cây cha-con/token/thời gian/chi phí của bản xuất Langfuse.
  20 test backend auth/tracing và 6 test frontend tracing đạt; `git diff --check` đạt.
  Không chạy lại toàn bộ backend, frontend build hoặc benchmark trả phí cho thay đổi tài liệu.

### Sinh cây hoàn chỉnh từ dữ kiện, giảm phụ thuộc lượt sửa AI (2026-10-18)

- Code dựng cấu trúc, nhánh và đường kết thúc; câu trả lời thực tế lấy từ slot claim đã
  duyệt, còn hiệu lực và đúng dự án. Không sinh nhánh factual thiếu căn cứ. Cây lưu phạm vi
  intent để đánh giá lại nhất quán; cây cũ giữ cách đánh giá trước đây. Không hạ ngưỡng cổng đo.
- AI chỉ viết hội thoại ngắn theo lô tối đa 4 intent, tối đa 3 lô đồng thời, có JSON schema
  chặt với OpenAI. Chỉ thử lại phần lời thoại không hợp lệ; lỗi API dùng hội thoại chuẩn và
  thông báo rõ. Client riêng timeout 90 giây/không retry mạng, không đổi chat/grader.
  Giữ tenant/actor context để theo dõi chi phí và quota. Cây không qua 19 chỉ số không trả thành công.
- Xưởng giữ spinner/làm mờ/khóa cây khi chạy; hoàn tất tự mở cây mới nếu không có sửa đổi
  chưa lưu. Cây vẫn là nháp, lead duyệt/công bố trước khi trainee dùng.
- Đã gọi OpenAI thật (`gpt-4.1-mini`) với dữ kiện của tác vụ AUTOMP: 3 claim mất 4,812 giây
  (24 nút/46 nhánh), đủ 18 claim mất 3,922 giây (26 nút/51 nhánh); cả hai 0 lỗi chặn,
  dùng được lời thoại AI, không dùng mẫu dự phòng. Đây là hai lần đo local, không phải cam kết
  thời gian mọi lần tạo. Không đổi tài liệu, cây đang công bố hoặc cấu hình production.
  Bằng chứng: [scenario_builder_20261018.json](../eval/results/scenario_builder_20261018.json).
- Test bao gồm timeout/JSON hỏng, cô lập dự án, phạm vi lưu lại, context tenant song song,
  job API lưu cây/đánh giá lại và cây chạy tới nút kết trong runtime trainee. Chưa deploy.
  Kết quả bộ kiểm tra cuối cùng ghi tại bảng thay đổi bên dưới; không gọi Anti theo yêu cầu người dùng.

### Chỉnh sửa linh hoạt và kho cây kịch bản theo dự án (2026-10-17)

- Khi sinh cây, spinner nằm giữa vùng cây làm mờ; khóa canvas/thanh công cụ và
  chặn chỉnh sửa/lưu bằng phím tắt. Khi tác vụ kết thúc, lớp phủ tự gỡ; vẫn mở
  được kho cây từ thông báo kết quả. Typecheck, 18 test Xưởng và Chrome local đạt:
  `aria-busy`, `inert`, blur/spin, không tràn ngang và mở khóa sau lỗi. Dùng job
  giả local không gọi AI; đã xóa fixture. Chưa đưa giao diện mới lên production.
- Kiểm tra chỉ đọc trên production: DEMO có 16 tài liệu, 15 ready; bản scan pháp
  lý The Mira lỗi OCR (rỗng, 0 chunk); An Phúc có hai tài liệu CV cùng tên ngoài
  phạm vi nội dung dự án và một chính sách đã hết hiệu lực. Lần tạo AUTOMP lỗi
  mới nhất dùng đúng 2 tài liệu An Phúc còn hiệu lực/ready, nội dung và SHA khớp
  manifest; 18 claim không trùng mã, trích dẫn khớp nguồn. Sinh lần đầu thành công
  ~49 giây, sửa timeout ~181 giây (`APITimeoutError`); không do lỗi đọc tài liệu.
  Không sửa/xóa tài liệu hoặc cấu hình production; backend timeout chưa sửa.
  Bằng chứng: [scenario_demo_documents_20261017.json](../eval/results/scenario_demo_documents_20261017.json).
- Ý định khách hàng dùng danh sách chọn tiếng Việt ở cả bảng sửa nhánh và tab
  nhánh của bước; không nhập mã tay. Ví dụ «Khách muốn chờ thêm» giữ mã
  `thoi_diem`; mã riêng do AI sinh/cây cũ vẫn được giữ và lấy điều kiện làm nhãn.
  Typecheck và 6 test editor đạt; Chrome đã kiểm dropdown tại nhánh E161.
- Bảng chi tiết nhánh chia cột nguồn/mũi tên/đích với độ rộng co được, tên bước
  xuống dòng; ô chọn trong cột có `min-width: 0`, vùng nội dung chỉ cuộn dọc.
  Chrome nhánh E161: khung rộng 391 px, scrollWidth bằng clientWidth; cả hai tên
  bước dài không chồng chữ/tràn cột. Typecheck và diff-check đạt.
- Xưởng có modal **Tạo kịch bản mới**: dựng thủ công từ tên/lời mở đầu/giọng điệu,
  hoặc chọn ngày và tài liệu dự án, trích dữ kiện rồi chọn các dữ kiện để sinh AI.
  Dùng đúng `studio_id` theo tenant từ catalog; không tự nạp cây/tài liệu demo.
- Thêm bước/nhánh tại từng thẻ (loại bỏ nút mũi tên thu gọn/mở rộng nhánh con để tinh giản chân thẻ, giữ nút «+ Thêm» tạo nhánh), kéo tay nắm hoặc dùng phím mũi tên để di chuyển,
  sửa thông tin/lời thoại/giọng điệu/dữ kiện/vùng cấm, đổi đầu và cuối nhánh,
  nhân bản/xóa/đổi bước mở đầu, hoàn tác/làm lại và tự sắp xếp. Bấm lời thoại để
  mở rộng đọc đầy đủ; bấm lời khách trên nhánh để xem/sửa toàn bộ câu mẫu.
- Canvas giữ chiều cao trong viewport; listener wheel không passive chặn cuộn
  trang khi zoom. Chrome đã xác minh zoom 57% → 79%, trang giữ scrollY = 0.
- **Lưu nháp** gọi POST `/api/scenario/store/projects/{pid}/trees`, tạo phiên bản
  trên đĩa kèm vị trí và báo cáo cổng đo. Backend kiểm lead/phạm vi tenant/dự án,
  mã trùng và liên kết; lưu nháp không ghi đè hoặc kế thừa phê duyệt của bản cũ.
  Sửa cây làm hết hiệu lực báo cáo đang hiển thị; phải lưu trước khi công bố.
- **Kho cây kịch bản** liệt kê mọi cây/phiên bản đã lưu của dự án để mở lại;
  đổi cây/dự án có nhắc khi chưa lưu. Trang `/lead/kich-ban` đổi nút thành
  **Xem kịch bản hiện tại**, từng dòng có liên kết tới kho cây của dự án.
- Đã kiểm Chrome thật tạo/thêm/sửa/kéo/mở rộng/zoom/lưu/tải lại và xem kho.
  Kiểm thử backend kho tạm và frontend/typecheck/build được ghi tại bảng bên dưới.
  Chưa gọi model thật để nghiệm thu lại luồng sinh AI mới; kiểm contract bằng mock.
  Test tích hợp PostgreSQL bị skip do DB local ở revision `1b290f004ce1` không có
  trong lịch sử migration checkout (head `b91f3c7d2e40`); không sửa DB trong task này.

### Thiết kế lại toàn diện Xưởng kịch bản phân nhánh /lead/kich-ban/xuong (2026-10-17)

- Thay thế giao diện nhúng iframe cũ bằng kiến trúc component React 19 / Next.js 15 bản địa, tuân thủ nguyên tắc thiết kế cao cấp, tối giản và phân cấp thị giác rõ ràng.
- Triết lý Progressive Disclosure: Thẻ Node trên Canvas hiển thị thông tin cốt lõi (tiêu đề bước, type badge semantic, icon đại diện, trích dẫn câu chuẩn ≤ 2 dòng, chỉ số nhánh vào/ra và cờ mồ côi/nút kết).
- Toàn bộ form cấu hình chi tiết (giọng điệu tone & intensity, topic, utterance_template có slot claim, allowed_claims picker, guardrails cấm nói, branching outgoing/incoming edges, review status & note) được chuyển sang Inspector Drawer dạng slide-over trượt từ phải sang.
- Không gian Canvas rộng vô tận: Hỗ trợ pan kéo mượt mà (pointer capture), zoom đa mức, vừa toàn màn hình (fit-screen), lưới dot-grid, minimap định vị thu nhỏ, thanh công cụ floating điều khiển và tìm kiếm/lọc node tự động focus.
- Đường nối nhánh trực quan SVG Cubic Bezier mượt mà, nhãn điều kiện phản hồi của khách hàng AI màu cam ấm nổi bật, bấm vào để mở drawer chỉnh sửa điều kiện.
- Bảo toàn 100% contracts và endpoints backend: `/api/scenario-studio/scenario/` (`extract`, `build/jobs`, `evaluate`, `store/projects/.../approve`), kiểm tra cổng đo 16 chỉ số (A cấu trúc, B căn cứ dữ liệu, C an toàn), chế độ xem trước/test run giả lập hội thoại, import/export JSON.
- Đạt kiểm thử: 11/11 tests `tests/scenario-studio.test.mjs`, 14/14 test pytest `tests/test_scenario_api.py`, `tsc --noEmit` đạt 0 lỗi, `npm run build` Next.js 57 routes thành công.

### Nghiệm thu trainee chat/voice với NOX v4 (2026-10-17)

- Tạo và chấm thật chat #7636 qua Chrome (4 lượt sale) và voice #7637 qua API
  trainee xác thực (3 lượt âm thanh tiếng Việt tổng hợp: TTS → ElevenLabs STT
  → gửi lượt → lưu WAV → kết thúc → hậu kiểm/chấm). Cả hai đã chấm, 17,6/20 tạm.
- Đối chiếu DB/API/Chrome: rubric ghim của phiên và SessionScore cùng ID bản đang
  dùng v4; đủ 6 mã/tên/trọng số/thang gốc, tổng 20/ngưỡng 16. Hộp im lặng chưa có
  tình huống được ghi chưa đủ cơ sở, có hàng đợi Lead; voice lưu đủ audio 3 lượt.
- **Chưa đạt về độ chính xác điều kiện áp dụng:** cả hai phiên được 2/3 cho
  `customer_number_anchor` dù khách chỉ hỏi số liệu, chưa tự đưa con số cụ thể như
  mô tả tiêu chí yêu cầu. AI đang suy rộng điều kiện; việc nạp đúng rubric không
  bảo đảm chấm đúng toàn bộ. Finding chưa sửa trong task kiểm thử này.
- Không đổi rubric đang áp dụng hoặc điểm phiên cũ. Hai phiên thử được lưu thật,
  có sử dụng dịch vụ AI. Voice chưa kiểm micro vật lý/thu âm browser; chỉ kiểm luồng
  âm thanh tổng hợp qua API và báo cáo Chrome. Hai ca chưa chứng minh độ ổn định
  thống kê. Receipt: [trainee_rubric_chat_voice_20261017.json](../eval/results/trainee_rubric_chat_voice_20261017.json).

### Tên và xoá phiên bản rubric, căn lề ghi chú (2026-10-17)

- Form có tên khung (1–160 ký tự), hiển thị trên khung đang dùng và lịch sử.
  Nhập từ tài liệu/bản cũ dùng tên file bỏ phần mở rộng hoặc tên mặc định.
- Xoá có hộp xác nhận, backend kiểm vai trò/tenant, chặn bản đang dùng (409),
  ghi nhật ký và xoá mềm. Bản đã xoá không đọc/áp dụng lại qua API admin; vẫn giữ
  rubric/trục cho phiên đã ghim và không tái sử dụng số phiên bản. Dùng cùng khoá
  tenant với tạo/áp dụng để tránh tranh chấp. Lỗi server action giữ hộp thoại, không báo thành công giả.
- Migration `5b5be88a7195` sinh từ model, đã đọc diff, upgrade và Alembic check đạt.
  Downgrade bị chặn khi có bản đã xoá. Ghi chú cuối thẻ trừ điểm được căn lề/đệm cùng nội dung.
- 90 test backend rubric động/API/schema (gồm phiên đã chấm và chưa chấm khi xoá),
  26 test frontend rubric, typecheck, Ruff và diff-check đạt. Chrome desktop/390 px
  hiện tên/nút xoá, ghi chú thẳng lề, không tràn ngang; mở rồi huỷ xác nhận xoá.
  Không xoá/lưu/áp dụng rubric thực tế hoặc gọi AI trong QA; chưa build/deploy,
  chưa có review Anti độc lập do điều kiện chấp nhận chế độ tự duyệt của bridge local.
  Receipt: [rubric_version_management_20261017.json](../eval/results/rubric_version_management_20261017.json).

### Thiết kế lại modal soạn rubric (2026-10-17)

- Thu gọn nguồn/cảnh báo và từng tiêu chí; giữ đầy đủ văn bản nguồn, trích dẫn,
  hành vi quan sát và mức điểm trong các mục mở riêng. Cỡ chữ nguồn không còn
  bị tiêu đề toàn cục phóng lớn. Desktop chia danh sách và cấu hình/chấm thử
  thành hai cột, màn hình hẹp dùng một cột; tổng trọng số/nút lưu luôn ở chân modal.
- Ô không hợp lệ tự mở các mục cha trước khi trình duyệt yêu cầu sửa. Tiêu chí
  mới tự mở và tiếp tục mở khi nhập tên. Không đổi API, payload hoặc công thức điểm.
- Mũi tên mở tiêu chí dùng SVG 16 px cùng mẫu có sẵn, căn giữa hàng thay cho
  ký tự phụ thuộc đường cơ sở của font; kiểm tra trực quan Chrome ở trạng thái đóng/mở.
- 23/23 test frontend rubric, typecheck và diff-check đạt. Chrome kiểm bản nháp
  có 6 tiêu chí ở desktop và viewport 390 px: không tràn ngang, nút lưu hiển thị;
  đã thử thêm/nhập tên/xóa tiêu chí tạm. Không lưu/áp dụng hoặc gọi AI trong lần QA này.
  Chưa build production hoặc deploy. Receipt: [rubric_modal_redesign_20261017.json](../eval/results/rubric_modal_redesign_20261017.json).

### Tiến trình nhập tài liệu và chọn tab Excel (2026-10-17)

- Nhập rubric có thanh tiến trình indeterminate cho bước đọc danh sách tab và bước
  phân tích/tạo đề xuất; không giả lập %. Chờ backend thành công mới mở form;
  thất bại dừng thanh, báo lỗi, giữ lựa chọn tab để thử lại.
- Tải `.xlsx` mở bộ chọn một/nhiều tab, không chọn sẵn; hiển thị số dòng/cột,
  tab ẩn và số ô công thức. Endpoint `/rubric/import/sheets` chỉ trả metadata,
  không gọi AI/lưu dữ liệu. `/import` kiểm danh sách `sheet_names`, chỉ trích nội dung
  tab được chọn; tab bỏ chọn có công thức không chặn nhập. Giữ guard toàn workbook
  và quyền/origin/BFF server token; caller cũ bỏ `sheet_names` tiếp tục đọc toàn bộ.
- File người dùng `Bang_Cham_Diem_Nhan_Vien_Sale_Mau.xlsx`: 3 tab, 0/15/28 ô công thức.
  Đã đọc riêng `Khung_Rubric_Chuan` đủ 5 tiêu chí và quy tắc, 5.273 ký tự;
  không có nội dung từ phiếu chấm/theo dõi nhân viên, không sửa file gốc hoặc gửi file này tới AI.
- 95 test backend/API rubric/Excel/catalog, frontend rubric 20/20, typecheck, Ruff
  và diff-check đạt. Chrome thật đã thấy giao diện mới; thử tải file tự động bị chặn
  do extension chưa có quyền file URL, chưa nghiệm thu upload end-to-end bằng trình duyệt.
  Chưa build, kiểm tải hoặc deploy; chưa review Anti độc lập do điều kiện chấp nhận
  chế độ tự duyệt của bridge local. Receipt: [rubric_sheet_selection_20261017.json](../eval/results/rubric_sheet_selection_20261017.json).
- Bổ sung regression tài liệu không liên quan: API trả 422, gọi AI một lần,
  không tạo nháp; UI dừng tiến trình/không mở form, hủy chọn/quá lớn không gọi API,
  mất mạng có thể thử lại. AI thật từ chối 4 mẫu tổng hợp: nấu ăn, tồn kho, KPI ngoài
  hội thoại và chỉ thị ép tạo rubric. Nhận diện nội dung vẫn phụ thuộc AI, chưa bảo đảm
  mọi tài liệu mơ hồ hay mọi prompt injection. Receipt: [rubric_irrelevant_documents_20261017.json](../eval/results/rubric_irrelevant_documents_20261017.json).

### Nhập rubric từ Excel .xlsx (2026-10-17)

- Form nhập nhận `.xlsx`; backend đọc bảng nhiều sheet, giữ tên sheet/tọa độ ô,
  số 0 và trọng số phần trăm. Dùng openpyxl/defusedxml, giới hạn 10 MB file, 20 MB
  giải nén, 20 sheet, 2.000 dòng/50 cột mỗi sheet, 50.000 ô và 40.000 ký tự văn bản.
  Kiểm tọa độ thực trước khi đọc để không phụ thuộc dimension do file khai báo.
- Công thức/ô lỗi bị từ chối kèm sheet/ô và hướng dẫn Paste Values; không đọc cache
  hoặc tự tính công thức. `.xls`/`.xlsb` cần lưu lại thành `.xlsx`; từ chối `.xlsm`,
  macro, file hỏng/mã hóa, XML có entity và dữ liệu vượt giới hạn trước khi gọi AI.
  Parser này chỉ nối vào nhập rubric; không mở rộng luồng tài liệu RAG/Lead.
- 90 test backend rubric/Excel/project-documents đạt; sau bổ sung regression macro,
  chạy lại 19 test Excel/API đạt. Frontend rubric 13/13, typecheck, Ruff và diff-check đạt.
  Có cảnh báo xuất trace do sandbox chặn mạng; chưa build hoặc kiểm lại trình duyệt thật.
- AI thật OpenAI gpt-4.1 nhập mẫu NOX 3 sheet thành công: đủ 6 mã, trọng số
  25/20/20/15/10/10, thang riêng, tổng 20/ngưỡng 16/phạt 2 đúng nguồn; không lưu/áp dụng.
  File mẫu đã render kiểm cả 3 sheet, kiểm giá trị sau export, chép vào Downloads và
  `mock-documents/rubrics/13_Rubric_NOX_Excel.xlsx` với hash trùng nhau.
  Receipt: [rubric_excel_20261017.json](../eval/results/rubric_excel_20261017.json).
  Chưa kiểm tải, bộ file doanh nghiệp thực tế rộng hoặc deploy; chưa có review Anti độc lập
  do bridge local cần chủ máy chấp nhận chế độ tự duyệt quyền.

### Sửa lỗi chấm thử NOX trên phiên #6450 (2026-10-16)

- Đã tái hiện bằng OpenAI gpt-4.1 sau khi người dùng cho phép: AI trả danh sách điểm
  từng lượt không hợp lệ, bị validator từ chối; không phải lỗi đọc PDF hoặc tên tiêu chí lạ.
  Phiên này có lượt sale 1/3/5/7/9. Grader nay gửi rõ danh sách số lượt gốc và yêu cầu
  không đánh số lại hoặc chấm lượt khách; kết quả sai schema/validation được sửa tối đa
  một lần, vẫn kiểm tra toàn bộ mã/thang điểm/trích dẫn. Không thêm retry lỗi quota/kết nối.
- Chấm lại cùng phiên với rubric NOX thành công ở service và Chrome: 0/20, 4 tiêu chí
  chưa đủ cơ sở, 2 lỗi thông tin có bằng chứng trừ 4 điểm tổng. Đối chiếu dữ liệu trước/sau
  service xác nhận session/điểm/lượt/bằng chứng/hàng đợi/rubric không đổi.
- 95 test scoring/rubric động/trial/evaluation và Ruff đạt, `git diff --check` sạch.
  Có cảnh báo xuất trace do sandbox chặn mạng. Chưa kiểm tải, calibration hoặc deploy;
  lần sửa kết quả được kiểm bằng test giả lập, lần AI thật sau sửa trả đúng ngay.
  Receipt: [rubric_trial_nox_6450_20261016.json](../eval/results/rubric_trial_nox_6450_20261016.json).

### Ổn định rubric động và báo cáo trainee (2026-10-16)

- Nhập tài liệu nhấn mạnh trọng số phần trăm độc lập với thang tổng. Đã tái hiện AI
  đổi 60%/40% thành 6/4; backend chặn cấu hình sai. Nay đề xuất sai schema/cấu hình
  được yêu cầu sửa tối đa một lần, vẫn kiểm tra đầy đủ trước khi trả vào form;
  không thử lại lỗi quota/kết nối ở bước này, không tự lưu hoặc áp dụng.
- Báo cáo có tab **Theo tiêu chí** cho mọi mã riêng, giữ đường dẫn tab cũ;
  không còn chỉ lọc mã `objection`. Màu điểm xét ngưỡng công ty trước mốc 75.
  Lịch sử trainee dùng ngưỡng/phiên bản ghim của từng phiên; API thống kê/hàng đợi
  giữ ngưỡng quy đổi có phần lẻ (151/200 = 75,5/100), tránh báo đạt sai do làm tròn.
- Form giữ nội dung và báo chưa xác nhận khi server action lưu/áp dụng bị lỗi.
  Mức điểm rubric không tô màu theo thứ tự danh sách; mô tả điều hướng dùng tiêu chí riêng.
- Đã kiểm: 246 test backend/API/rubric/evaluation/practice/usage/schema; toàn bộ
  frontend 224/224, typecheck, build production 57/57, Ruff và Alembic check đạt.
  Test backend có cảnh báo xuất trace Langfuse do sandbox chặn mạng, không có test thất bại.
- Chrome thật: mở form, thêm tiêu chí riêng, đổi tổng 10/ngưỡng 8, đổi binary 0/1,
  chặn chấm thử thiếu mô tả, đóng form giữ nguyên bản đang dùng v3/60 điểm.
  Không lưu/áp dụng cấu hình thử lên công ty hiện có.
- AI thật nhập/chấm hội thoại tổng hợp theo hai tiêu chí 60/40%, thang 1–5 + binary,
  tổng 10/ngưỡng 8/phạt 1; điểm gốc 5 và 1, tổng 10/10, trích dẫn đã kiểm.
  Receipt: [rubric_stability_20261016.json](../eval/results/rubric_stability_20261016.json).
  Đây là smoke test, chưa calibration bằng dữ liệu nhân viên thật hay kiểm tra tải đồng thời;
  chưa deploy, chưa có review Anti độc lập do yêu cầu chấp nhận tự duyệt của bridge local.

### Hợp nhất migration current và rubric sau khi lấy stash (2026-10-16)

- Merge revision `170b8fd21216` nối `b91f3c7d2e40` và `7a14d9efeba6` thành một head;
  không thêm thao tác schema hoặc dữ liệu trong merge revision.
- DB local đã có đủ schema rubric nhưng thiếu nhánh rubric trong `alembic_version`.
  Đã đối chiếu model, CHECK constraint và backfill trước khi ghi nhận nhánh đã áp dụng,
  rồi nâng lên merge head. Số dòng ở 7 bảng liên quan không đổi.
- `alembic upgrade head`, `alembic check`, Ruff và 68 test schema/rubric đạt.
  Chưa chạy lại toàn bộ `dev.sh`, frontend hoặc kiểm thử trình duyệt cho lần sửa này.

### Lỗi kết nối AI không khóa nhầm ngân sách (2026-10-15)

- Client OpenAI/Gemini tương thích OpenAI và embeddings theo dõi từng lần thử bằng
  trace HTTP, chỉ giữ cờ kết nối. Nếu tất cả lần thử đều thất bại trước khi gửi HTTP,
  không có usage thực, ghi 0 USD và giải phóng lượng token dự trù. Giữ nguyên SDK retry.
- Timeout đọc/ghi, lỗi server ở lần trước, transport không có bằng chứng hoặc sự kiện
  trace mới chưa nhận diện vẫn cần đối soát. HTTP 401 ở lần cuối không xóa bất định
  của lần thử trước đã gửi request. Không tắt guard ngân sách hoặc sửa hạn mức công ty.
- Đối soát riêng lượt kiểm thử DEMO `074d7a9e-7de2-4535-a7fa-efe4817bc88b` từ NULL
  về 0 USD: sandbox đã chặn TCP tới proxy nội bộ, chưa gửi tới nhà cung cấp. Giữ lỗi gốc,
  có nhật ký `usage.reconcile`; không tự suy luận 0 USD cho các bản ghi lỗi cũ khác.
- Đã kiểm 156 test usage/quota/LLM/RAG/API/rubric, Ruff đạt; nhập mẫu 05 bằng model thật
  thành công, giữ 60/40%, thang 1–5 và binary, tổng 10/ngưỡng 8, phạt 1. Sau thử thật,
  DEMO có 0 lượt chưa định giá trong tháng. Chưa kiểm lại trình duyệt hoặc deploy.
  Bằng chứng: [đối soát](../eval/results/usage_pre_dispatch_repair_20261015.json),
  [nhập mẫu thật](../eval/results/rubric_import_after_usage_repair_20261015.json).

### Rubric riêng theo công ty: nhập tài liệu, lưu nháp và chấm thử (2026-10-15)

- Mở rộng rubric động: 1–30 tiêu chí chấm riêng, tên/mã/trọng số và thang số nguyên
  theo công ty (0–1000, ví dụ 1–5, 0–10) hoặc Đạt/Không đạt (0/1). Thang tổng tối đa
  1–1000, ngưỡng đạt và mức phạt theo thang tổng. AI giữ tiêu chí/thang gốc, không ép
  vào bốn nhóm; thiếu hoặc có công thức chưa hỗ trợ thì cảnh báo để quản trị duyệt.
- Điểm tiêu chí/override lưu theo thang gốc; grader kiểm đúng mã và giới hạn của rubric
  ghim. Tổng DB giữ quy đổi 0–100, độ phân giải 1%; báo cáo/trial đổi về thang tổng.
  Dashboard/progress/xét chứng nhận mới chỉ gộp rubric đang dùng, hàng đợi dùng ngưỡng
  của phiên cũ. Lịch sử và điểm đã lưu không đổi khi áp dụng bản mới.
- Migration `7a14d9efeba6` đã áp local; giữ điểm/thang 100 và thứ tự bốn trục cũ,
  thay CHECK viết tay, từ chối downgrade mất dữ liệu rubric động. Mẫu 05 trong
  Downloads và `mock-documents/rubrics/` có hai tiêu chí, thang 1–5 + Đạt/Không đạt,
  tổng 10/ngưỡng 8; chưa áp dụng mẫu này vào công ty thật.
- Bản mở rộng đã kiểm: 172 backend/API/schema; sau chỉnh biên độ duyệt theo thang
  gốc, chạy lại 87 rubric/scoring/lead đạt; dictionary chạy lại 13/13.
  Frontend toàn bộ 211/211, Ruff/typecheck, build 55/55 và Alembic check đạt.
  Backend đang chạy localhost:8000 đã trả OpenAPI giới hạn 30 tiêu chí và thang 1000.
  Lần kiểm tra đầu bị quota chặn; đã đối soát lỗi kết nối và nhập mẫu 05 bằng model thật
  thành công (xem mục ngân sách phía trên). Chấm rubric động bằng model thật đã smoke
  ngày 2026-10-16; chưa calibration. Chrome đã kiểm form admin ngày 2026-10-16,
  chưa kiểm toàn bộ luồng trình duyệt admin → trainee → Lead bằng rubric động.
  Receipt: [rubric_native_scales_20261015.json](../eval/results/rubric_native_scales_20261015.json).
- Sửa lỗi nhập tài liệu có luật trừ điểm trước đó: model trả `points` là số nguyên,
  backend tạo chuỗi chuẩn `−N điểm tổng` để lưu/chấm, không phụ thuộc model diễn
  đạt trường `effect`. Không đổi API frontend hoặc cấu trúc rubric đã lưu.
  Đã kiểm: 62 test rubric/scoring/admin, Ruff đạt; model thật nhập chính mẫu 01
  trong Downloads giữ trọng số 30/25/25/20, ngưỡng đạt 75 và trừ 10 điểm mỗi lỗi.
  Receipt: [rubric_import_01_fix_20261015.json](../eval/results/rubric_import_01_fix_20261015.json).
- `/cong-ty/khung-danh-gia`: nhập tay hoặc tải Excel .xlsx/PDF có chữ/TXT/Markdown (10 MB,
  tối đa 40.000 ký tự). Bộ bốn nhóm chỉ là mặc định, tối đa 12 mục quan sát mỗi tiêu chí;
  chỉnh trọng số, ngưỡng đạt, mức điểm phủ đủ thang tiêu chí không chồng lấn và một mức
  trừ điểm tổng cho mỗi lỗi thông tin INCORRECT có dẫn chứng.
- AI nhập thành đề xuất có cấu trúc, kèm nguồn và cảnh báo KPI ngoài hội thoại.
  Chỉ giữ trích dẫn khớp nguyên văn; trích dẫn không khớp bị bỏ, tiêu chí được
  đánh dấu đề xuất cần quản trị kiểm tra. Văn bản rubric lưu cùng phiên bản,
  tách khỏi kho RAG sản phẩm. Nhập tài liệu chưa tự lưu hoặc áp dụng.
- Lưu tạo bản nháp bất biến; mở lại hoặc chỉnh lịch sử tạo bản sao mới. Áp dụng
  là thao tác riêng, có bước xem lại; khóa giao dịch theo tenant chống trùng số
  phiên bản và tranh chấp active. Phiên đã mở giữ rubric đã ghim, phiên mới mới đổi.
- Chấm thử chọn trong 30 hội thoại hoàn thành gần nhất, dùng cùng grader/công thức
  điểm và fact-check đã lưu, không ghi score/turn/review thật. Có điểm, trích lời,
  nhận xét và cảnh báo; đổi cấu hình xóa kết quả thử cũ. Backend kiểm company_admin
  và tenant; BFF giữ bearer ở server, chặn origin/đường dẫn không hợp lệ.
- Nhóm chưa có cơ hội/thiếu cơ sở có điểm NULL và lý do; tổng quy đổi theo các
  nhóm đã đánh giá, chuyển Lead xem lại. Báo cáo hiển thị phiên bản rubric;
  biểu đồ/trung bình và Lead sửa điểm giữ được NULL. Không gán 0 cho kỹ năng chưa
  thể đánh giá. Tiêu chí con chưa có điểm hoặc trọng số riêng.
- Migration `fcc6aeeece13` đã áp local; `alembic check` sạch, dictionary khớp model.
  Đã kiểm: 141 backend/API/schema; 63 frontend, typecheck, build production 55/55
  và Ruff đạt. Sau sửa schema/provenance, 23 test rubric và 6 test giao diện rubric
  được chạy lại trên bản cuối, đều đạt.
  Model thật với tài liệu/hội thoại tổng hợp: nhập 4 nhóm/11 tiêu chí, trọng số
  100%, loại KPI doanh thu CRM; chấm có trích đúng lời và bỏ chấm phản đối khi khách
  chưa phản đối. Receipt: [rubric_smoke_20261015.json](../eval/results/rubric_smoke_20261015.json).
- Chưa nghiệm thu trình duyệt/tài liệu công ty thật, calibration chất lượng chấm
  hoặc deploy. Đã smoke form admin trên Chrome với dữ liệu demo ngày 2026-10-16.
  Chưa có review độc lập Anti vì bridge tự duyệt chưa được chủ máy
  chấp nhận theo hướng dẫn local. Hướng dẫn: [RUBRIC.md](RUBRIC.md).

### Hướng dẫn sử dụng chỉ vào nút thật trên trang (2026-10-17)

- Sale, trưởng nhóm và quản trị công ty có hướng dẫn mở ra bằng **mục lục**: mỗi phần (tính năng) là một thẻ bấm được,
  có icon, số bước, dấu «Đã xem» và thanh tiến độ.
- Bấm một phần: hướng dẫn chuyển tới trang đó và làm sáng lần lượt từng ô/nút thật kèm khung giải thích đặt cạnh.
  - Thứ tự đặt khung: phải → dưới → trên → trái; vùng quá lớn thì neo góc dưới phải.
  - Ví dụ: ô «Dự án», nút «Bắt đầu luyện tập», thanh lọc hàng chờ duyệt, nút «Viết góp ý mới».
  - Mốc là thuộc tính `data-tour` gắn trên giao diện, gồm cả mốc chung của `PageShell`: tiêu đề, nút chính, vùng nội dung.
  - Trang chưa có dữ liệu thì dùng mốc dự phòng (vùng nội dung). Không thấy mốc nào thì khung hiện giữa màn hình kèm
    lời giải thích.
- Nút: «Tiếp», «Bỏ qua phần này» (sang tính năng tiếp theo, chuyển trang), «Quay lại», «Mục lục», nút đóng; phím ←/→/Esc.
- Nội dung theo vai trò trong `lib/onboarding.ts`, tên nút đúng như trên màn hình:
  - sale: 7 phần, 23 bước;
  - trưởng nhóm: 8 phần, 27 bước;
  - quản trị công ty: 9 phần, 29 bước.
  - Đội vận hành nền tảng không có hướng dẫn.
- Chỉ tự hiện **lần đầu** mỗi tài khoản trên một trình duyệt (ghi nhớ ở trình duyệt).
  - Nút «Hướng dẫn» có chữ trên thanh trên cùng (điện thoại chỉ hiện icon) mở lại mục lục bất cứ lúc nào.
  - Trình duyệt chặn lưu trữ thì không tự hiện.
- Khung dùng một font (Be Vietnam Pro), không dùng thẻ `h1`–`h6`, icon lucide thay ký tự đặc biệt.
- Sửa kèm: bảng điều khiển trưởng nhóm tràn ngang trên điện thoại (509px trên màn 390px) do lưới chưa có `grid-cols-1`.
- Kiểm tra: 5 test.
  - Mọi mốc hướng dẫn trỏ tới phải có trong mã giao diện hoặc menu.
  - Chỉ hiện lần đầu; mục lục bấm được, chuyển trang, làm sáng, mốc dự phòng.
  - Bỏ qua phần, quay lại, mục lục, «Hoàn tất», Esc; nút trên thanh trên.
  - Frontend 216/216, typecheck và production build đạt.
  - Chạy thật bằng Chrome ẩn với tài khoản demo sale và trưởng nhóm ở 1440×900 và 390×844: chuyển trang và làm sáng
    đúng nút thật.
  - Chưa chụp luồng quản trị công ty (chỉ test kiểm mốc).

### Giọng khách AI theo tính cách và cảm xúc từng lượt (2026-10-16)

- Backend chọn giọng ElevenLabs theo chân dung đã lưu của phiên, không theo `xung_ho` trình duyệt gửi
  (`tts.voice_profile`). Mỗi tính cách (nóng tính, dè dặt, phân tích, cả tin, người lớn tuổi) có một giọng nữ/nam
  và một nhịp nền riêng.
- Tính cách đọc từ chữ tự do của chân dung theo thứ tự: ô «Phong cách hành vi», tên ma trận, rồi độ khó.
  Người lớn tuổi (theo hoàn cảnh hoặc xưng hô cô/chú/bác/ông/bà) được ưu tiên hơn tính cách.
- Cảm xúc khách trả mỗi lượt theo câu của sale được cộng lên nhịp nền với độ chênh lớn hơn trước (`EXPRESSION_SHIFT`),
  giới hạn trong ngưỡng ElevenLabs. Bản ghi âm cả cuộc gọi dùng cùng giọng và nhịp.
- Giọng nam mặc định (khi không nhận ra tính cách) đổi từ George sang Brian; George đọc tiếng Việt chậm gấp đôi các giọng khác.
- `ELEVENLABS_PERSONA_VOICES` ghi đè giọng theo tính cách, để gắn giọng tiếng Việt trong Voice Library.
- Kiểm tra: 14 test mới về chọn giọng, thông số, endpoint theo chân dung. pytest 871 passed, Ruff, `alembic check`
  sạch. Gọi thật 12 mẫu ElevenLabs được nhận. Chưa nghe kiểm, chưa thử trên trình duyệt.
- Tăng độ chênh cảm xúc dựa trên đo cùng giọng, cùng câu: `speed` đổi thời lượng thật ±25–30%, `stability` 0,2 làm
  cao độ dao động hơn ~25%, `style` gần như không đổi gì. Vì vậy độ chênh dồn vào tốc độ (giận +0,18, bối rối −0,18,
  hoài nghi −0,12, hứng thú +0,10) và độ ổn định; nhịp nền các tính cách kéo về gần 1,0 để không chạm giới hạn.
  Gọi thật 8 mẫu: nóng tính nữ giận 1,86 s, bối rối 2,52 s, hoài nghi 2,64 s; dè dặt nam giận 2,12 s, bối rối 3,14 s
  cho cùng một câu.
- Chặn ElevenLabs đọc lan man: âm thanh dài quá `max(4 s, 1 s + số ký tự / 12)` thì đọc lại một lần với giọng ổn định
  hơn (tính phí 2 lần). Vẫn dài thì báo lỗi, để phòng gọi dùng giọng trình duyệt thay vì phát âm thanh lạ.
  Trước đó đo được 4/43 lần câu khoảng 2 s trả về 7–30 s. pytest 875 passed, Ruff sạch.

### Đồng bộ padding phòng luyện thoại với phòng chat (2026-10-16)

- Đồng bộ container phần thân màn hình thiết lập phòng gọi (`CallRoom` phase `setup`) với `PracticeRoom`: sử dụng container `mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-7` thay cho `call-room-body` không có padding/max-width, khắc phục tình trạng thẻ nội dung bị dính sát vào viền ngoài màn hình.
- Đạt kiểm tra typecheck và practice mode test.

### Tài khoản test cho demo showcase, giới hạn token AI theo IP (2026-10-16)

- `PYTHONPATH=src python -m backend.db.seed_showcase --count 20` tạo `test01..test20@dealmind.vn`
  (sale tập sự trong công ty demo, «Nhóm Sunrise», mật khẩu ngẫu nhiên in một lần; chạy lại giữ
  mật khẩu, `--reset-passwords` cấp lại). `--leads N` tạo thêm `testlead01..NN@dealmind.vn`, mỗi lead
  quản lý một «Nhóm dùng thử NN» có mọi dự án demo và sale test được chia đều vào các nhóm này;
  `--password` đặt mật khẩu chung biết trước thay cho mật khẩu ngẫu nhiên. `--mark <email>` đánh dấu thêm tài khoản có sẵn (vd. tài
  khoản demo công khai trên trang đăng nhập). Cần chạy `demo_seed` trước.
- Cờ `users.is_test_account`: mọi lượt LLM của tài khoản test bị chặn (429) khi tổng token
  (input + cached + cache_write + output, lượt đang chạy tính theo dự kiến) của **cùng IP** trong
  24 giờ gần nhất vượt `SHOWCASE_IP_DAILY_TOKENS` (mặc định 200.000; 0 = tắt). Tài khoản thường
  không bị giới hạn theo IP; hạn mức công ty vẫn áp dụng như cũ.
- IP: Next chuyển tiếp IP đầu tiên trong `X-Forwarded-For` (do Caddy đặt) cho backend; backend
  chỉ tin header này khi request đến từ `TRUSTED_PROXY_CIDRS`. IP lưu ở `usage_events.client_ip` và
  hiện trong log request (`ip=`).
- Giới hạn: STT/TTS (giây, ký tự) không quy ra token nên không tính vào hạn mức IP; tác vụ nền
  không có IP (vd. chấm điểm sau phiên) không bị chặn theo IP. Người dùng chung một mạng NAT
  (Wi-Fi sự kiện) dùng chung một hạn mức.

### Phân loại tài liệu theo loại sản phẩm của từng dự án (2026-10-15)

- Mỗi dự án có loại sản phẩm `real_estate` (bất động sản) · `vehicle` (ô tô – xe máy) · `general` (sản phẩm khác).
  Mặc định tự nhận bằng quy tắc từ khóa trên tên dự án và 3 đoạn đầu mỗi tài liệu đã lập chỉ mục
  (`admin.project_products`, `document_insights.detect_product`); lẫn hai loại hoặc chưa đủ dữ kiện thì là «sản phẩm khác».
  Không gọi model.
- Lead sửa ở tab Tài liệu (`POST /api/v1/lead/documents/product/{project}`; `null` = quay về tự nhận). Thao tác ghi audit,
  chỉ báo «đã lưu» khi backend trả thành công. Migration `d5f1a7c3e208` thêm `projects.product_type` (NULL = tự nhận).
- Hai loại tài liệu mới: `specs` (thông số) và `warranty` (bảo hành).
  Loại bắt buộc theo loại sản phẩm:
  - bất động sản: bảng hàng, chính sách bán hàng, pháp lý;
  - xe: bảng giá, chính sách bán hàng, thông số kỹ thuật;
  - sản phẩm khác: bảng giá, chính sách bán hàng.
  Tên loại hiển thị theo sản phẩm (ví dụ «Bảng giá xe», «Giấy tờ – đăng ký») ở lead, quản trị công ty và trang tài liệu của sale.
- Tài liệu rõ ràng thuộc loại sản phẩm khác dự án (ví dụ bảng giá xe nạp vào dự án căn hộ) bị báo «nên kiểm tra»
  và không được tính vào độ phủ. Dự án chưa có tài liệu thì gợi ý theo chính file đang nạp.
- Kiểm tra: 29 test lõi, 1 test API mới, test catalog dự án; pytest 853 passed (bỏ qua 1 test MinIO có lỗi từ trước).
  Ruff sạch, `alembic check` sạch. Frontend 207/207 test, typecheck sạch. Chưa build production, chưa thử trên trình duyệt.

### Nói lại sau lỗi nhận dạng trong phòng gọi (2026-10-15)

- Nút retry cũ gửi lại audio đã thu, không mở lượt thu mới. Khi chưa nhận dạng được câu, giao diện nay tách `Nói lại câu này` và `Nhận dạng lại bản thu`.
- `Nói lại câu này` bỏ audio/khung hình đang chờ của lần lỗi, mở lại nút nói và hướng dẫn thu câu mới; không tự thu hoặc gửi request. Giữ nút/phím cách để nói, thả ra mới gửi. `Nhận dạng lại bản thu` giữ khả năng gửi lại audio khi dịch vụ tạm lỗi.
- Lỗi AI sau khi đã có bản nhận dạng vẫn retry đúng câu/số lượt cũ, không gọi ASR lại hoặc tạo lượt trùng.
- 5 regression trọng tâm và nhóm 68 test phòng gọi/giọng nói/tờ phao/quota đạt; typecheck và diff check đạt. Chrome với micro giả lập + phản hồi ASR 422 xác nhận không upload khi bấm nói lại hoặc đang giữ nút, chỉ gửi khi nhả. Chưa micro thật; chưa chạy lại build cho thay đổi retry này.

### Phòng gọi: sửa kẹt mở cuộc gọi và bố cục livecall-studio (2026-10-15)

- Timer mở gọi 1,4 giây bị hủy/đặt lại khi object `useMic` đổi theo mức âm khoảng 18 lần/giây. Bỏ timer và nhánh bỏ qua timer trong môi trường test; regression chạy với timer trình duyệt và hook micro đổi object đã bắt lỗi trên code cũ, đạt trên bản sửa.
- Thiết bị sẵn sàng thì tạo phiên ngay. Phiên Sale mở lời trước không chờ avatar nạp WASM để mở micro; trạng thái lượt nói độc lập với tiến độ tải hình ảnh.
- Bố cục theo mẫu local `livecall-studio`: nền/token chung, video khách và camera Sale thu nhỏ, transcript + mục tiêu/tờ phao ở phải, thanh điều khiển cố định dưới. Tờ phao mặc định đóng, nội dung dài cuộn riêng. Header gọn, có toàn màn hình và xác nhận lưu phiên khi quay lại.
- Chrome với micro/camera giả lập: mở phòng 1,18 giây khi thiết bị đã sẵn sàng, API start 0,48 giây trong một lần đo local; cold start từng đo 2,8–6,8 giây tùy tải máy. Avatar thật tải được; desktop 1440×900 và mobile 390×844 giữ video/nút điều khiển trong khung nhìn, không tràn ngang/lỗi JavaScript. Đây không phải cam kết độ trễ production.
- 209 test frontend đạt; 5 regression trọng tâm chạy lại đạt. Typecheck và production build 57/57 trang đạt. Chưa micro/camera thật hoặc review Anti (bridge tự duyệt chưa được chủ máy chấp nhận trong phiên).

### Khắc phục CI PR #48 (2026-10-15)

- Phòng gọi cho phép thử lại sau khi micro bị từ chối; camera hoặc bộ chụp khung hình lỗi vẫn tiếp tục hội thoại bằng micro và hiển thị lý do.
- Chọn gọi thoại giữ `practice_mode` cùng dự án, chân dung và kịch bản. Test frontend theo giao diện hiện tại: AppShell/AppTopBar, nút camera và liên kết mở phiên mới.
- Bỏ hai file test dispatch/grade coaching gọi hàm không tồn tại (`test_practice_coached_dispatch.py`, `test_coached_grade_persist.py`); luồng cây hiện tại và hậu kiểm tiếp tục được kiểm tra ở `test_practice_scenario.py` và `test_api/test_practice_chat.py`. Không thêm chấm điểm trực tiếp vào hội thoại.
- Ruff sạch; migration từ DB trống và `alembic check` đạt. 43 test backend coaching/persona/kịch bản, 207 test frontend và production build đạt. CI GitHub backend/frontend của PR #48 và push `d0b052e` đã xanh. Chưa kiểm thiết bị micro/camera thật.

### Sửa toàn bộ 17 lỗi CI call-room sau redesign UI (2026-10-16)

- `CallRoom.tsx`: thêm `setEnableCamera(false)` trong `hangUp` và trong nhánh `customer_hangup_reason` của `processPendingTurn` để dừng camera khi kết thúc cuộc gọi (trước đây dựa vào `setPhase("ended")`).
- `CallRoom.tsx`: di chuyển `uploadTurnAudio` vào trong nhánh `customer_hangup_reason` để lưu ghi âm lượt sale ngay cả khi khách cúp máy; bản gốc bỏ qua upload do `return true` sớm.
- `call-room.test.mjs`: cập nhật 17 assertion phản ánh hành vi mới (chuyển trang trực tiếp thay vì màn hình "ended"; bỏ `customer-face` / "Camera đang tắt" ở chế độ audio; bỏ badge ElevenLabs trong transcript; test lỗi chấm điểm kiểm tra navigation thay vì retry UI).
- Chạy `node --test tests/call-room.test.mjs`: 52/52 pass.

### Phòng luyện chat: tích hợp nút bắt đầu/kết thúc trên thanh trạng thái (2026-10-15)

- `PracticeRoom.tsx`: bỏ thẻ màn hình chờ riêng khi chưa mở phiên (`!sessionId && !ended`), render trực tiếp toàn bộ giao diện phòng chat (cột mục tiêu và khung trò chuyện).
- Thanh trạng thái phía trên luôn hiển thị khi ở tab Nhắn tin:
  - Khi chưa bắt đầu (`!locked`): đèn xám + `CHƯA BẮT ĐẦU`, nút hành động góc phải hiển thị `Bắt đầu phiên` (màu xanh `bg-blue`).
  - Khi phiên bắt đầu (`locked`): đèn đỏ nhấp nháy + `ĐANG GHI PHIÊN`, nút hành động tự động chuyển thành `Kết thúc phiên` màu đỏ (`bg-flag`).
  - Bổ sung thông báo lỗi inline dưới thanh trạng thái nếu khởi tạo phiên không thành công (`startError`).
  - Cập nhật placeholder textarea và text hướng dẫn khung chat khi chưa bắt đầu phiên.
- Tests: `practice-mode.test.mjs` (2/2 pass), `practice-chat.test.mjs` (14/14 pass); TypeScript typecheck EXIT: 0.

### Gom toàn bộ điều hướng luyện tập về 1 trang `/trainee/phong-luyen` (2026-10-15)

- `PracticeRoom.tsx`: khi chọn "Gọi thoại", điều hướng trực tiếp về `/trainee/phong-luyen?mode=voice` kèm bộ lọc dự án/persona/kịch bản (bỏ `practice_mode=guided/solo` và `/trainee/phong-goi`).
- `phong-luyen/page.tsx`: nhận diện `params.mode === "voice"` để bật `channel="voice"` (`CallRoom`), các trường hợp còn lại render `channel="chat"` (`PracticeRoom`).
- `phong-goi/page.tsx`: chuyển hướng toàn bộ về `/trainee/phong-luyen?mode=voice` giữ nguyên query string.
- `trainee/page.tsx`: nút "Gọi thử với khách AI" chuyển link về `/trainee/phong-luyen?mode=voice`.
- Tests: `practice-mode.test.mjs` đạt 2/2 tests pass; typecheck EXIT: 0.

### CallRoom & PracticeRoom UI polish (2026-10-15)

- `CallRoom.tsx`: Mic chuyển sang checkbox toggle (thay Meter); consent pop-up 1 lần + localStorage `dealmind.call.consent`; nút gọi tách thành "Gọi video" / "Gọi thường"; màn hình kết thúc dùng icon check xanh (`bg-ok-soft`/`text-ok`) thay PhoneOff đỏ.
- `PracticeRoom.tsx`: Nút "Nhắn tin" chuyển thẳng sang `?mode=chat` (không qua popup `confirmChat`); xóa bước `confirmChat`; thêm màn hình inline "Bắt đầu phiên nhắn tin" trong chat view khi `sessionId === null`.
- Tests: call-room 43/49 (6 pre-existing), practice-mode 2/2. Typecheck clean.

### Đồng bộ breadcrumb và header giữa phòng gọi và phòng luyện (2026-10-15)

- `app-nav.ts`: cập nhật `isActive` để khớp `/trainee/phong-goi` vào mục `/trainee/phong-luyen`, giúp thanh topbar hiển thị đầy đủ breadcrumb (`Luyện tập / Phòng luyện tập`) và menu sidebar giữ trạng thái active khi vào phòng gọi (mode voice / guided).
- `CallRoom.tsx`: xóa nút "×" ở header màn hình chuẩn bị gọi ("Tham gia cuộc gọi") và đồng bộ bố cục header (`px-5 py-5 sm:px-8`, `clamp(22px,2.5vw,26px)`) chuẩn hóa theo phòng nhắn tin (`PracticeRoom.tsx`).
- Typecheck EXIT:0.

### CallRoom polish: difficulty colors, mic checkbox, synced sections (2026-10-15)

- `kit.tsx`: thêm tone `"gold"` → `border-warn-edge bg-warn-soft text-warn` (vàng amber).
- `admin.ts`: DIFFICULTY 1→`good`(xanh), 2→`gold`(vàng), 3→`warn`(đỏ).
- `CallRoom.tsx` setup phase:
  - Xóa dòng "ElevenLabs đã sẵn sàng" — STT status block chỉ hiện khi chưa sẵn sàng.
  - Micro chuyển sang checkbox toggle (`checked={mic.state==="ok"}`, onChange gọi `mic.start()`/`micStop()`).
  - Section headers đồng bộ chat room: bỏ `bg-mist`, thêm icon xanh + `text-[13.5px] font-semibold`.
  - `sessionGoals`: numbered circles `bg-blue-soft text-blue` + dividers như chat room.
  - "Cách điều khiển": danh sách numbered circles thay key-value rows.
- Typecheck EXIT:0.

### CallRoom setup phase redesign (2026-10-15)

- `CallRoom.tsx` — setup phase (chuẩn bị gọi) thiết kế lại:
  - **Customer card**: avatar chữ cái + tên + dự án + badge độ khó + 3 chip trait (`behavior_style` / `buying_intent` / `primary_objection`).
  - **Hai nút gọi**: "Gọi video" (bật camera, border blue-soft) + "Gọi thường" (chỉ giọng nói, bg-ink) thay nút đơn "Bắt đầu cuộc gọi".
  - **Kiểm tra phần cứng**: unified row styling cho Micro và Camera (icon vuông 36px + status chip + level meter / toggle camera + preview nhỏ 220px).
  - **Bố cục 2 cột**: cột phải = Hardware check → Mục tiêu phiên → Điều khiển (mục tiêu chuyển sang cột phải nằm giữa hardware và controls).
  - `cameraPanel()` bỏ tham số `preview` (live phase không cần preview trong panel).
- Typecheck EXIT:0.

### Chat room redesign + Logo/DealMind sync (2026-10-15)

- `PracticeRoom.tsx`: xóa voice picker popup, deepfake avatar (`TextCustomerFace`), `goToVoice()`, `navigating` state, hint text "Chọn Nhắn tin hoặc Gọi thoại".
- Nút "Bắt đầu luyện tập" gọi `startSession()` trực tiếp (không qua popup mode picker).
- Chat mode layout đổi sang `lg:grid-cols-[280px_minmax(0,1fr)]` — Goals panel đầy đủ bên trái, chat bên phải.
- Chat frame header: avatar circle "KH" + tên persona + dot trạng thái (Đang hoạt động / Ngoại tuyến).
- Input area mới: emoji picker (trái, 30 emoji phổ biến) + textarea + paper plane send (tròn, xanh) + attachment "+" (popup 3 option: ảnh/video/file, placeholder "Tính năng đang phát triển").
- Nút "Tôi đang bí" chuyển lên trên input area.
- Logo: `Logo.tsx` default `h-8`, AppNav `h-8`, Nav `h-9`; chữ "DealMind" `text-blue` (#006397) ở cả AppNav + Nav.
- Typecheck EXIT:0.

### Logo removebg, favicon, loading animation, chu DealMind nhat hon (2026-10-15)

- Logo: `Logo.tsx` doi sang `/images/new_logo-removebg-preview.png` (nen trong); sidebar `h-6`, marketing nav `h-8`.
- Favicon/tab browser: copy logo moi vao `app/icon.png`; metadata `layout.tsx` tro den `/images/new_logo-removebg-preview.png`.
- Chu "DealMind": doi `text-blue` sang `text-ink2` (gray nhe, doc hon tren nen trang).
- Loading bar: `NextTopLoader` doi `var(--dm-brand-dark)` sang hex `#006397` (CSS var khong work trong JS prop); them `shadow` glow effect xanh.
- Typecheck EXIT:0.

### Redesign UI nạp tài liệu (2026-10-15)

- `ProjectDocuments.tsx`: thiết kế lại toàn bộ phần nạp/danh sách tài liệu, giữ nguyên logic.
  - **File input**: thay `<input type="file">` thô bằng vùng kéo thả có icon, text hướng dẫn, visual state (hover/disabled).
  - **Form fields**: tách label rõ ràng, hiệu lực từ–đến gộp thành 1 hàng với mũi tên, font mono cho textarea nội dung trích xuất.
  - **Alert**: error/notice đổi thành pill có icon (⚠️/✓) thay vì dòng chữ đơn.
  - **Document cards**: badge trạng thái inline (Đang xử lý / Lỗi / Ngoài hiệu lực / Sẵn sàng) với dot màu; card được chọn highlight `border-blue/30 bg-blue-soft/30`.
  - **Nút action**: "Lưu và xử lý" có spinner khi busy; "Sinh cây" có icon play.
  - Empty state có icon và text hướng dẫn.
- Typecheck EXIT:0.

### Logo mới, màu DealMind và breadcrumb đồng bộ vào header (2026-10-15)

- Logo mới: `Logo.tsx` trỏ tới `/images/new_logo.png` (2048×2048 square), xóa `/public/logo.png` và `/public/images/logo.png`.
- Text "DealMind" trong sidebar (`AppNav.tsx`) và marketing nav (`Nav.tsx`) đổi sang `text-blue` (#006397) để đồng bộ màu logo mới.
- Breadcrumb đồng bộ vào header: `AppTopBar.tsx` dùng prefix matching (`startsWith(href + "/")`) để hiển thị breadcrumb cho cả trang động (e.g. `/admin/cong-ty/[id]`, `/lead/du-an/[id]`).
- `PageShell.tsx`: xóa phần render breadcrumb trong nội dung trang (breadcrumb prop giữ nguyên trong type nhưng không render nữa).
- Typecheck EXIT:0.

### Admin dashboard redesign — SaaS style (2026-10-15)

- `PlatformDashboardView.tsx`: redesign toàn bộ UI theo phong cách SaasAble admin template, giữ nguyên logic data/state.
  - **Row 1 KPI**: thay 4 card float riêng bằng `ConnectedStatGrid cols={4}` — connected-border pattern (rounded-[28px] + overflow-hidden, mỗi cell dùng `border-r border-b border-line`).
  - **Row 2 Chart**: container `rounded-[28px] border border-line shadow-section` (thay `rounded-2xl shadow-bento`); metric tab thành pill segmented control `rounded-[20px]` với tab active `rounded-[16px]`.
  - **Row 3 Company table**: thay card-per-row sang table-style rows trong container `overflow-hidden rounded-[28px]`; mỗi row xếp rank-số + avatar + name + progress bar + sessions/cost + Badge.
  - Tất cả `shadow-bento` → `shadow-section`; `rounded-2xl` → `rounded-[28px]` trên section containers.
- Import thêm `ConnectedStatGrid` từ `../ui`.
- Typecheck EXIT:0 (58/58 pages).

### Trainee dashboard redesign theo admin template (2026-10-15)

- Viết lại `app/(app)/trainee/page.tsx` theo SaasAble admin dashboard pattern:
  - **Row 1**: 4 StatTile với `delta` chip (▲/▼ điểm vs phiên đầu) — OverviewCard pattern.
  - **Row 2** (2/3 + 1/3): `ScoreSparkline` SVG area chart (AnalyticsOverviewChart pattern) + `AxisSkillRow` progress bars (AnalyticsTopRef ProgressCard pattern).
  - **Row 3** (1fr + 1fr + 280px): Panel "Việc hôm nay" + Panel "Phiên gần đây" + sidebar card "Chặng đang học" (mini progress bar + quick links).
  - Bỏ `card p-4.5`, dùng `rounded-[20px] border border-line bg-paper p-5 shadow-bento` nhất quán.
- Build: 58/58 trang, typecheck EXIT:0.

### S3 app UI kit nâng cấp (2026-10-15)

- `ui.tsx`: thêm `delta` trend chip vào `StatTile` (▲/▼ % với màu ok/flag), `StatsGrid` wrapper, `Panel` có slot `footer` + link action đổi sang `text-blue`, `Row` có slot `leading`, `DeltaChip` standalone, `SectionCard` (24px radius, MainCard equivalent từ admin template).
- `PageShell.tsx`: cải thiện breadcrumb separator (`/` thay `›`), tracking chữ, font-size h1 giảm nhẹ về 24px, gap-y 1.5.
- Build: 58/58 trang, typecheck EXIT:0.

### Animation scroll + S2 enterprise components (2026-10-15)

- Thêm hệ thống animation cuộn trang: `[data-animate]` + `.in-view` CSS + IntersectionObserver (`AnimateProvider.tsx`).
- Áp `data-animate`/`data-delay` vào Hero, CTA, FAQSection, StarFeatures, HowItWorks, Metrics, RevenueActivation, Roles.
- S2 component mới: `Testimonials.tsx` (masonry testimonial-10), `Integrations.tsx` (pill chips integration-2), `BenefitStats.tsx` (big-number benefit-5).
- S2 trang mới: `/gia-ca` (pricing-9 3-column), `/bao-mat` (6 security pillars + compliance strip).
- Mở rộng trang chủ: thêm CapabilityMarquee → StarFeatures → Roles → BenefitStats → Testimonials → Integrations trước CTA.
- Cập nhật `lib/nav.ts`: thêm `/gia-ca` và `/bao-mat` vào ROUTES, NAV_ROUTES hiển thị cả hai.
- Kiểm chứng: typecheck EXIT:0, build production thành công.

### Thiết kế lại toàn bộ giao diện theo phong cách Enterprise (2026-10-15)

- Thay thế toàn bộ bảng màu warm-brown sang cool zinc/slate + xanh dương đơn sắc (#2563eb).
- Token name giữ nguyên (`--dm-teal` → `#2563eb`), value thay để không phá vỡ component cũ.
- Cập nhật Nav, Hero, CTA, HowItWorks, Roles, SessionCard, StarFeatures, AppNav, LoginForm, form.tsx, và toàn bộ ~30 component trong `components/app/`.
- Loại bỏ hoàn toàn `brand-dark` trong className; thay bằng `blue`/`blue-hi` nhất quán.
- Kiểm chứng: `npx tsc --noEmit` EXIT:0 qua tất cả tasks; commits b9071ce–c530178.

### Chuẩn hóa kích thước font chữ toàn hệ thống về ~14px (2026-10-15)

- Chuẩn hóa typography scale theo yêu cầu người dùng: giảm cỡ font toàn diện về ~14px (chuẩn SaaS dashboard).
- Điều chỉnh trong `src/frontend/app/globals.css`:
  - `html { font-size: 14px; }` và `body { font-size: 14px; line-height: 1.5; }`.
  - `.btn { font-size: 14px; padding: 8px 18px; border-radius: 9px; }`.
  - `.flow-node { font-size: 14px; padding: 9px 13px; }`, `.flow-node small { font-size: 11.5px; }`.
  - `.eyebrow { font-size: 11.5px; }`.
  - Header nền tảng và `PageShell`: tiêu đề h1 clamp về `21px - 25px`, mô tả `14px`, breadcrumb `13px`.
- Chuẩn hóa điều hướng `AppNav.tsx`:
  - Group title: `text-[11.5px]` uppercase tracking-wider.
  - Menu link: `text-[14px]`.
  - User profile / account: `text-[14px]` (tên), `text-[12px]` (email/avatar), `text-[11px]` (role tag), `text-[13px]` (nút đăng xuất).
- Thay thế toàn diện hơn 500 vị trí lạm dụng `text-[16px]`, `text-[15.5px]`, `text-[15px]`, `text-[14.5px]` ở các card, bảng dữ liệu, danh sách và form sang cỡ `text-[14px]`.
- Kiểm chứng: `npm run typecheck` vượt qua 100% không có lỗi, `npm run build` tạo bundle production thành công 56/56 static pages.

### Hoàn thiện dự án và kiểm chứng (2026-10-14)

- Chủ dự án chốt phạm vi chỉ hoàn thiện dự án, chưa release. Giữ nguyên tài khoản,
  mật khẩu, phiên đăng nhập và cấu hình Stripe production; không sửa thêm Stripe.
  Các bản sửa bên dưới nằm ở working tree local, chưa commit/push/deploy.

- Gỡ hẳn «Điểm nghẽn của đội» theo yêu cầu chủ sản phẩm: trang, menu và nội dung
  dẫn tới mục này; không thêm phân loại phản đối vào bộ chấm. Nhân sự Lead chỉ
  hiển thị dữ liệu backend; bỏ thao tác thêm/sửa/xóa chỉ đổi state. Quản trị công ty
  vẫn quản lý tài khoản qua API thật. Sửa breadcrumb dự án công ty, trạng thái lỗi
  báo cáo và lỗi tải dữ liệu; phiên backend hết hạn chuyển qua route xóa cookie.
- Caddy chuyển riêng POST `/api/v1/billing/webhook` đến backend. Hóa đơn đến muộn
  được đối soát theo mã invoice và snapshot gói, kể cả từ thuê bao cũ; không đổi
  ngược quyền của thuê bao mới. Chưa gắn được Checkout thì trả non-2xx để retry.
  Hoàn tiền/tranh chấp đọc trạng thái hiện tại từ Stripe, lưu điều chỉnh và cảnh
  báo quản trị; giữ quyền sử dụng theo quyết định chủ sản phẩm. Biểu đồ tiếp tục
  tách tiền thật/test/unknown; gói lịch sử không suy từ gói hiện tại.
- Phiên voice bắt buộc đồng ý xử lý/lưu audio; camera có đồng ý riêng, tùy chọn.
  DB lưu phiên bản thông báo, người đồng ý và thời gian server. Vision chỉ được
  gửi sau khi lượt sale thật đã lưu, kiểm chủ phiên/tenant/đồng ý ở backend; lưu
  tóm tắt cho sale và Lead xem lại, không lưu video gốc, không tham gia rubric.
- Công ty mới mặc định audio 30 ngày, phiên/báo cáo 365 ngày. Giữ nguyên chính
  sách hiện hữu, kể cả null không tự dọn. Compose có maintenance mỗi giờ, mặc
  định chưa bật profile cho tới khi backup/preview được chấp nhận; công
  ty chưa đủ điều kiện purge được báo blocked và không chặn các công ty khác.
  Không chạy xóa dữ liệu ứng dụng trong đợt sửa. Hai migration `e93c1a50d246`,
  `f4b216c08a35` đã áp DB local; thử upgrade/downgrade ở schema riêng rollback.
- Code local cho môi trường production từ chối AUTH_SECRET rỗng/ngắn/khóa dev công khai và mật khẩu seed
  mặc định. `/ready` kiểm revision DB và kho object; `/api/ready`, healthcheck và
  smoke deploy dùng readiness thật. CI chạy thêm test frontend. Chuẩn hóa màu
  component bằng token và cỡ chữ dưới 11px thành 12px.
- Kiểm chứng: toàn bộ backend bản cuối 801 đạt/1 bỏ qua vision E2E; bộ liên quan
  billing/maintenance/media/migration/readiness 65 đạt và API vision persistence đạt.
  Frontend 172 đạt, typecheck/build 56/56 đạt. Server production thử trên local với khóa rỗng
  bị chặn, khóa hợp lệ trả readiness 200; Caddy validate đạt. Chrome kiểm nhân
  sự thật, menu đã gỡ và đường dẫn cũ 404; không mở camera/micro hay thu tiền.
  Đã chạy hai phiên API thật local trên schema riêng: chat/voice, TTS/ElevenLabs,
  audio MinIO và báo cáo sale/Lead đều đạt; 10 usage events, 0 chưa định giá,
  ước tính 0,01389381 USD trong ngân sách mới 2 USD. Đã dọn schema/audio tổng hợp.
  Chưa kiểm thanh toán thẻ hoặc camera thật.
  Codex tự thực hiện, không gọi Anti theo lựa chọn người dùng. Báo cáo kiểm chứng:
  [RELEASE_READINESS.md](RELEASE_READINESS.md).

- Kiểm production 2026-10-14 theo URL người dùng cung cấp: frontend/backend
  `97ba247`, APP_ENV=production, DB revision `4ecd8cf93fd3`; ready và webhook đang
  404. CI main `20da86a` bị chặn bởi test cache-write đã được sửa local. Nhánh dev
  có commit `a18ad55` mới; theo xác nhận người dùng, tiếp tục checkout hiện tại
  `feat/wire-all-feature` mà không pull. Chưa commit/push/cutover ứng dụng.
- Phát hiện dump production 13/10 là 0 byte. Đã chuẩn bị backup atomic có mutex,
  validate DB/archive, quyền file mới 0600; 5 test backup + Bash syntax/Ruff đạt.
  Deploy CI và tay đều bắt buộc backup trước migration, cron dùng helper chung
  và log lỗi. Đã tạo backup production mới, phục hồi vào DB QA và chạy 8 migration
  tới f4b216c08a35/Alembic check đạt: giữ hash thuê bao, retention và số dòng dữ
  liệu chính. DB QA đã dọn; DB ứng dụng và cron cũ chưa đổi. Receipt tại
  `eval/results/release_paid_smoke_20261014.json` và
  `eval/results/release_migration_rehearsal_20261014.json`.

### Khách AI nữ mới và xác nhận sử dụng hình ảnh (2026-10-13)

- Thay cặp asset nữ DH_live bằng clip `gemini_generated_video_4ad66e78.mp4`
  do chủ máy cung cấp: 720×404, 25 FPS, 250 landmark/500 frame thuận-ngược.
  Giữ nền gốc, bỏ audio nguồn, dùng TTS hiện có; URL video/dữ liệu/bridge có
  phiên bản cache mới. Nguồn và checksum ghi ở `public/dh-live/NOTICE.md`.
- Trang gọi thông báo phân tích biểu cảm trực tiếp trong trình duyệt. Checkbox đồng ý mặc định bỏ chọn mỗi
  lần mở trang; chặn bắt đầu gọi và mở camera trước khi đồng ý, kể cả đã nhớ
  bật camera. Camera tùy chọn sau xác nhận; bỏ chọn ở bước chuẩn bị dừng stream,
  kể cả quyền camera trả về muộn. Xác nhận hiện ở frontend, chưa lưu chứng từ DB.
- 33 test CallRoom, 18 test DH_live, typecheck và build production đạt.
  Chrome xác minh avatar mới và thông báo với nút gọi bị khóa; không nhận
  đồng ý thay người dùng, không mở micro/camera hay gọi API model để kiểm tra.
  Đã dọn thư mục trung gian của lần xử lý; giữ video nguồn và hai asset triển khai.

### Ghép giao diện dev và thông báo cá nhân (2026-10-13)

- Giữ navbar thu gọn từ dev, bỏ tên công ty dưới logo theo lựa chọn chủ sản phẩm.
  Theme company/platform chỉ áp vùng nội dung. Gói dịch vụ vẫn truy cập ở cuối
  sidebar công ty, kể cả khi thu gọn; thông báo cá nhân và dấu đã đọc thông báo
  hệ thống tiếp tục lưu trên backend, không chuyển về localStorage.
- Giao diện tài liệu ưu tiên bản dev, hỗ trợ nhúng theo dự án. Gợi ý loại/độ phủ
  đã được khôi phục ngày 14/10 trong cùng bố cục; lỗi quota tải/lưu
  tiếp tục mở thông báo hạn mức. Test kiểm cả giao diện riêng và nhúng cố định dự án.
- Quản trị công ty có CRUD/sắp xếp chặng và bài học ở lộ trình, cùng cấu hình
  ẩn chi tiết rubric khỏi sale. Migration nối `971b2a630df7` đã áp local, Alembic
  còn một head; `alembic check` không phát hiện thao tác schema còn thiếu.
- 135 test backend liên quan và 166 test frontend đạt; Ruff, typecheck và build
  production đạt. Chưa nghiệm thu thao tác trực tiếp trên trình duyệt/deploy.

### Cải tiến bộ lọc Tài liệu sản phẩm (Dropdown dự án & Thể loại tài liệu) (2026-10-13)

- Cập nhật trang Tài liệu sản phẩm của Trainee (`/trainee/tai-lieu`, `StudyView.tsx`):
  - Thay thế chip filter gộp cũ bằng Dropdown chọn dự án (`<select>`) lấy 100% dữ liệu động từ backend (`projects` API) kèm tổng số tài liệu theo từng dự án.
  - Bổ sung cụm Button phân loại theo Thể loại tài liệu (`⚖️ Pháp lý`, `📋 Chính sách bán hàng`, `🎁 Chính sách khuyến mãi`, `🏷️ Bảng hàng`, `🏦 Chính sách vay`, `📄 Quy trình & Khác`) kèm badge đếm số lượng tài liệu tương ứng theo dự án đang chọn.
  - Hỗ trợ Smart Filter cho "Chính sách khuyến mãi": Vì backend DB và schema hiện chỉ có 7 loại `kind` chuẩn (`legal`, `sales_policy`, `price_list`, `loan_policy`, `process`, `reference`, `other`) và chưa có enum `promotion` độc lập, frontend tự động lọc kết hợp giữa các tài liệu gắn nhãn `sales_policy`/`other` có chứa từ khóa khuyến mãi/ưu đãi/chiết khấu.
  - Tách bộ lọc trạng thái đọc (Tất cả / Chưa đọc / Bắt buộc) thành hàng lựa chọn riêng biệt, lọc đồng thời 4 chiều kết hợp tìm kiếm từ khóa.
- Đã xác minh: `npm run typecheck` và `npm run build` thành công 100% (53/53 trang).

### Mở rộng độ rộng container các trang (Max-Width 1600px) (2026-10-13)

- Mở rộng container dùng chung của toàn bộ các trang tại `PageShell.tsx` và `PageSkeleton.tsx` từ `max-w-[1200px]` lên `max-w-[1600px]`, tăng độ rộng mô tả `max-w-[85ch]` giúp tận dụng không gian màn hình lớn (1080p, 2K).
- Mở rộng phòng luyện tập (`PracticeRoom.tsx`), phòng gọi thoại (`CallRoom.tsx`), phòng test (`CallRoomTest.tsx`) và quản lý tài liệu (`ProjectDocuments.tsx`) từ `max-w-[1400px]` lên `max-w-[1600px]`, giúp bố cục 2 cột (Chat/Voice stage + Goals/Scorecard) thoáng và rộng rãi hơn.
- Cập nhật `.wrap` trong `src/frontend/app/globals.css` lên `max-width: 1600px;`.
- Đã xác minh: `npm run typecheck` và `npm run build` thành công 100%.

### Nâng cấp kích thước font chữ toàn diện toàn hệ thống (+1px và chuẩn hóa tỷ lệ đọc) (2026-10-13)

- Tăng font base toàn hệ thống tại `src/frontend/app/globals.css`: `html` và `body` từ `16px` lên `17px` (`line-height: 1.6`), giúp toàn bộ typography `rem`-based (Tailwind default classes) tự động tăng tỷ lệ thuận.
- Nâng cấp kích thước các component atoms trong `globals.css`: `.eyebrow` (14px), `.btn` (16px), `.flow-node` (16px), `.flow-node small` (13.5px).
- Bổ sung +1px cho toàn bộ hệ thống lớp `text-[...px]` trên 90 files component và page (`PracticeRoom`, `CallRoom`, `SessionCard`, `AppNav`, `PageShell`, `ChatTranscript`, `CompaniesView`, v.v.):
  - Lời thoại chat / transcript và body chính nâng từ `15px` lên `16px`.
  - Loại bỏ triệt để các font siêu nhỏ `< 11px` (các nhãn 9.5px - 10.5px được đưa lên sàn `11.5px` - `12px`).
  - Tiêu đề trang (`PageShell`, `PracticeRoom`, `CallRoom`) nâng từ `clamp(22px, 2.5vw, 26px)` lên `clamp(24px, 2.7vw, 28px)`.
- Xác minh: TypeScript typecheck (`npm run typecheck`) và Next.js build production (`npm run build`) hoàn tất thành công 100% (53/53 trang).

### Chuyển đổi toàn bộ font chữ sang Be Vietnam Pro (2026-10-12)

- Thay thế toàn bộ `Open Sans` và `Source Serif 4` bằng `Be Vietnam Pro` (`next/font/google`)
  cho cả phần hiển thị (display/headings) và văn bản thân (body text) trên toàn bộ ứng dụng.
- Cấu hình subsets `latin` và `vietnamese`, weights từ 300 đến 800; xuất biến `--font-be-vietnam-pro`.
- Cập nhật design tokens tại `src/frontend/app/globals.css`: map `--font-display`, `--font-body`, `--font-serif`
  về `var(--font-be-vietnam-pro)`. Giữ `Geist Mono` cho mã code, token và số liệu tabular.
- Tinh chỉnh letter-spacing tiêu đề `-0.015em` và line-height `1.15` tối ưu khoảng cách dấu tiếng Việt.
- Typecheck (`npm run typecheck -- --incremental false`) và build production (`npm run build`) đạt thành công (54/54 trang).


### Nhập hạn mức bằng GB và phút (2026-10-13)

- Form tạo/sửa gói, hạn mức công ty và phần bổ sung dùng GB/phút thay byte/giây.
  Enterprise hiển thị 3 GB và 3.000 phút; 1 GB = 1.024 MB theo quy ước catalog.
  Chấp nhận số thập phân, quy đổi về byte/giây nguyên khi gửi backend; giữ trống/0,
  ngân sách dạng chuỗi và giá trị cũ khi mở/lưu nguyên, kể cả thời lượng lẻ giây.
- 16 test frontend platform-console và typecheck đạt; kiểm đơn vị/default/max,
  quy đổi payload, phần bổ sung, trống/0, giới hạn lớn và lưu nguyên không lệch.
  Chrome xác minh trực tiếp form Enterprise 3 GB/3.000 phút; không lưu gói thử,
  đổi DB hoặc tạo file tạm. Chưa deploy.

### Tích hợp Apple Tahoe Liquid Glass Button vào marketing (2026-10-15)

- Install `motion` ^14.2.0. Copy component gốc vào `components/ui/apple-tahoe-liquid-glass-button.tsx`
  (web approximation dùng SVG displacement + backdrop-filter, không phải Apple native API).
- Tạo `CTAGlass.tsx`: section 480px dùng `LiquidGlassViewport` với `hero_sales_coaching.jpg`
  làm nền; `LiquidGlassButton` cho primary CTA; overlay `bg-black/45` đảm bảo text contrast.
- `(marketing)/page.tsx`: thay `CTA` bằng `CTAGlass`.
- Xác minh: `tsc --noEmit` không có lỗi.

### Redesign marketing UI - Phase 1 (2026-10-15)

- Xóa tokens không dùng khỏi `globals.css`: `--dm-lime`, `--dm-lime-light`, `--dm-hb-blue`,
  `--dm-hero-from`, `--dm-hero-to`, `--dm-glow-*` và `@keyframes dm-glow-pulse`. Thêm
  `--dm-slate/soft/edge` thay thế.
- `Hero.tsx`: Bỏ eyebrow text, bỏ `font-serif italic` mixing; DemoCard redesign thành
  màn hình chat thực tế với fact-check inline (không còn fake tab UI).
- `Nav.tsx`: Bỏ section number `01 02 03` khỏi mobile menu.
- `HowItWorks.tsx`: Bỏ `01 · ` prefix khỏi tab labels; thay per-tab `font-mono eyebrow`
  bằng `<h3>` heading; bỏ fake-precise `92%`; bỏ `bg-lime/20`.
- `RevenueActivation.tsx`: Bỏ lime-colored step dots, dùng neutral border circles;
  thay `bg-lime` badge bằng `bg-teal-soft`; loop arrow dùng `text-teal`.
- `CTA.tsx`: Chuyển sang dark section (`bg-brand-dark`), bỏ `font-serif italic`.
- Xác minh: `tsc --noEmit` không có lỗi.

### Đăng ký và nâng cấp gói Quy Mô Lớn (2026-10-13)

- Scale 29.490.000 VND/tháng hỗ trợ Stripe Checkout và nâng cấp từ Standard/
  Enterprise. Catalog có đúng bốn gói, `self_service=true` cho Scale; giao diện
  dùng nút đăng ký/nâng cấp sẵn có, không còn yêu cầu liên hệ quản trị cho gói này.
- Snapshot nâng cấp đã trả không chặn nâng cấp tiếp. Snapshot mới giữ snapshot
  gói nguồn để đối soát hóa đơn cũ khi đang chờ Scale; nguồn chỉ hợp lệ khi còn
  khớp gói/giá đang có quyền. Không cho rollback về gói nguồn sau khi Scale đã trả.
  Hóa đơn chưa trả giữ quota/gói cũ; webhook lặp không ghi trùng, gia hạn giữ Scale.
- 47 test backend billing và 11 test frontend billing, typecheck/Ruff đạt.
  Chứng từ/số đo trong báo cáo giữ nguyên; bỏ ghi chú lịch sử sửa và thao tác DB.
  Không gọi Stripe trả phí hoặc đổi giao dịch/thuê bao hiện hữu để kiểm thử;
  chưa browser/deploy. Không tạo file/audio/log tạm.
  Theo xác nhận cho phép sửa đổi sau thông báo lệch remote, thực hiện trên
  checkout hiện tại; local vẫn chậm hơn origin/dev 9 commit, không tự pull.

### Đo lại mixed-model và định giá theo mẫu hiện tại (2026-10-13)

- API thật: Terra trích claim/sinh/sửa cây, GPT-4.1 chấm cuối phiên,
  GPT-4.1-mini khách/classifier; fact-check vẫn GPT-6 Luna qua MODEL_NAME.
  TTS thực tế tts-1, STT Scribe v2. 86 response OpenAI + 12 ElevenLabs;
  usage × giá 0,30179782 USD, cộng reservation lỗi kết nối 0,09384450 USD
  thành 0,39564232 USD dưới trần đợt đo 2 USD. Chưa đối soát hóa đơn/số dư.
- Voice 12 lượt 0,06348752 USD, đủ 12 điểm; 172,15 giây audio.
  Cây mới gồm trích claim 0,12832050 USD; sửa 0,08969480 USD. Hai cây qua
  gate có điều kiện với 5/2 cảnh báo cần lead xem; không coi là pass không lỗi.
  Báo cáo giữ chứng từ từng request và tách chi phí đo giọng sale/dở dang,
  tái định giá không cache, giả định hành vi voice chủ đạo và dự phòng/margin.
- Chủ sản phẩm chọn mức theo mẫu: Standard 3.390.000, Enterprise 10.190.000,
  Scale 29.490.000 VND/tháng. Migration c84f2e67a913 đã áp DB local; guard
  Free/Standard/Enterprise/Scale 3/35/105/305 USD. Giữ quota công khai,
  override, thuê bao DEMO 8.990.000 VND và 19 usage lịch sử (hash trước/sau khớp).
  Thêm rate Terra/GPT-4.1 và cache-write; giữ chỗ theo phí ghi cache cao hơn,
  tách cache-read/write khỏi input và không cộng reasoning hai lần.
  10 usage DEMO cũ chưa định giá vẫn chặn guard tháng, cần đối soát riêng;
  không gán 0 hoặc áp giá mới ngược để mở khóa.
- 78 test backend, 25 frontend, typecheck/build 57 routes, Ruff và Alembic check
  đạt. Regression kiểm rate/cache-write, guard, migration lặp/downgrade,
  override, quota, Checkout mới và giá thuê bao cũ. Không tạo audio trên đĩa;
  runner/JSON/log tạm được dọn, chứng từ tối thiểu giữ trong báo cáo chính.
  Chưa micro/browser end-to-end, mẫu dài/thư viện lớn, deploy hoặc đối soát invoice;
  chưa review Anti do bridge yêu cầu chủ máy chấp nhận bỏ duyệt quyền.

### Doanh thu và lịch sử giao dịch nền tảng (2026-10-13)

- Bảng nguồn thanh toán hiển thị `Stripe` cho các hóa đơn Stripe; bỏ hậu tố tiếng
  Anh khỏi giao diện. Biểu đồ/bộ lọc dùng nhãn «Thử nghiệm», vẫn giữ nguồn nội bộ
  và cách loại khoản thử nghiệm khỏi tiền thu thực. Theme `.platform-console`
  chỉ bao cột nội dung; đã bỏ ghi đè sidebar/nav để admin dùng `AppNav` chung
  với các role khác (nền, màu active, khoảng cách, desktop/mobile). 35 test frontend,
  typecheck/build đạt; Chrome xác minh sidebar active nâu và ba badge Stripe.
- Biểu đồ cột doanh thu nằm ngay trong dashboard `/admin#doanh-thu`, không còn
  mục sidebar riêng. API `GET /platform/revenue` tổng hợp `daily` theo ngày,
  currency/nguồn trên toàn bộ bộ lọc; tổng kỳ lấy cùng tập dữ liệu, không phụ
  thuộc trang giao dịch. Tách tiền thật/thủ công, test và chưa xác minh; tiền
  dạng chuỗi/BigInt, không gộp VND/USD. Chỉ hình học SVG dùng Number.
- Lọc công ty/ngày/nguồn với tham số `revenue_*`, chọn tiền tệ trong biểu đồ;
  tooltip và bảng từng ngày giữ số tiền chính xác, khoảng cách cột theo ngày thật.
  Lịch sử giao dịch gấp gọn bên dưới, giữ mở khi phân trang. Hồ sơ công ty trỏ
  về dashboard; link `/admin/doanh-thu` cũ redirect và giữ bộ lọc/phân trang.
  Lỗi tải doanh thu hiển thị riêng, không giả thành số 0 hay che số liệu AI.
- Migration `10f1894b0301` đã áp local, thêm `platform_payments.source` và index
  ngày trả/ngày ghi nhận. Manual cũ chỉ backfill khi có audit đúng tenant;
  Stripe mới lấy livemode từ provider, Stripe cũ giữ unknown đến khi đối soát.
  Không cộng test/unknown vào tiền thu thật, không cho client nhập giả nguồn.
- GET trực tiếp ba hóa đơn DEMO xác minh test, customer/subscription/số tiền
  khớp DB; đã ghi audit phân loại. Tổng test 8.933.358 VND, tiền thu thật ghi nhận
  0 VND tại lần kiểm tra. Sổ giao dịch và audit giữ trong DB; file kiểm tra đã xóa.
  Sổ hiện gồm invoice đã đối soát/nhập thủ công, chưa nhập toàn bộ lịch sử Stripe;
  chưa trừ phí/thuế hay phân bổ doanh thu kế toán. Hoàn tiền/tranh chấp hiện có
  sổ điều chỉnh riêng theo bản sửa 2026-10-14, không đổi tiền thu gộp.
- Khi thêm sổ thanh toán: 86 backend/23 frontend, Alembic check đạt. Khi chuyển
  vào dashboard: 4 backend revenue, 20 frontend dashboard/chart/tracing,
  typecheck/build 57 routes/Ruff đạt. Chrome kiểm biểu đồ, bảng từng ngày,
  lọc tiền thật và link cũ giữ phân trang; không còn tab sidebar. Chưa deploy/thanh toán
  live; chưa review Anti do bridge yêu cầu chấp nhận bỏ duyệt quyền.

### Catalog FinOps và quota riêng từng dịch vụ (2026-10-13)

- Migration `b470c91a820e` đã áp DB local: Standard 2.990.000 VND, 15 users,
  500 MiB, budget 30 USD; Enterprise 8.990.000 VND, 45 users, 3 GiB, 98 USD;
  Scale 29.990.000 VND, 110 users, 10 GiB, 330 USD theo hợp đồng, không Checkout.
  Chỉ thay từng mặc định cũ; giữ override/operator config, Free và giá thuê bao đã ký.
- Theo quyết định mới, migration `d9a6f10b7c42` khôi phục 250/800/2.500 phiên,
  600/3.000/5.000 phút STT; thêm 500.000/1.500.000/5.000.000 ký tự TTS,
  20/60/200 lượt xử lý kịch bản và 250.000/1.000.000/4.000.000 token nạp/tháng.
  Free giữ 30 phiên/không voice; thêm 4 lượt kịch bản, 50.000 token nạp.
  Đây là cấu hình sản phẩm, không phải trung bình đo được. Giữ cấu hình riêng;
  không chuyển phần dư quota giữa dịch vụ.
- Trừ/giữ chỗ theo tenant/tháng UTC trước provider. Trích claim hoặc build/sửa
  tính một yêu cầu; sửa tự động trong build không thêm lượt. Token ingestion tách
  khỏi query embedding; ký tự TTS không cộng vào tiền API Gemini token. Giữ dự trù
  quota khi mất usage, không coi attempt không rõ chi phí là miễn phí.
  Giá và ngân sách nội bộ vẫn giữ từ FinOps; UI/API công ty/lead không trả USD,
  cost/reserved tiền hoặc tác vụ đồng thời. Platform vẫn đọc đầy đủ và đối soát.
- Sửa seed, DB rate cho lượt gọi mới và preset GPT-4.1-mini, Gemini, STT;
  thêm cache rate thiếu và GPT-6 Luna short-context Standard đang có usage local.
  Gemini TTS seed dùng token thay ký tự. Giữ snapshot rate/cost lịch sử;
  10 usage cũ chưa định giá vẫn chặn ngân sách tháng đó, cần operator đối soát.
  Chưa xử lý tự động giá long context/cache write/tier/vùng GPT-6.
- Hiện riêng giá gia hạn đã ký; chọn lại Checkout còn mở khi giá/tiền tệ đổi sẽ
  expire link cũ và tạo link đúng catalog. Đối soát invoice/proration vẫn giữ snapshot.
- Riêng DEMO đã được chủ máy cho phép đồng bộ thuê bao Stripe **test** và DB
  từ 6.990.000 lên 8.990.000 VND/tháng; hóa đơn chênh lệch test 1.949.361 VND
  đã trả, giữ `paid_until` 2026-11-12T16:21:45Z và usage cũ. Đối soát hai lần
  không ghi trùng; session DB độc lập xác minh giá, quota Enterprise và audit.
  Giao dịch và audit giữ trong DB; file snapshot kiểm tra đã xóa theo yêu cầu.
- 164 test backend liên quan billing/usage/FinOps/quota mới, platform, tài liệu,
  voice/RAG/embedding/schema; 32 test frontend, Ruff, typecheck, production build
  57 routes và Alembic check đạt. Đã kiểm quota từng dịch vụ, reservation/lỗi,
  concurrency, auto-repair, query không trừ ingestion, bảo mật API, migration
  lặp/downgrade/override, giá Checkout và hợp đồng cũ.
  Chưa browser/deploy/thanh toán thật; chưa review Anti do bridge yêu cầu chủ máy
  chấp nhận bỏ duyệt quyền. File ghi kết quả kiểm tra đã xóa theo yêu cầu.

### Lần benchmark trước với cấu hình cũ (2026-10-13)

- Đã gọi API thật bằng tài liệu demo: chat 10/12/15 lượt,
  voice 12 lượt, embedding 50.000 token và một lần tạo cây. Khi đo đã ghi
  prompt/output, request/response ID, usage, hash/duration và Billing;
  không ghi ledger tenant hoặc sửa runtime/quota. File gốc đã xóa theo yêu cầu.
- Tổng OpenAI usage/request × giá chính thức 0,14871744 USD, dưới trần task 2 USD;
  190 request OpenAI và 12 STT đã có receipt tại thời điểm đo. Một STT mất response khi ghi file,
  giữ riêng reservation 0,00081944 USD để đối soát; không coi là miễn phí/thành công.
- Chat 15 lượt thiếu điểm 14 lượt. Billing 5,84 → 5,79 USD tại lần đọc
  sau đo, chưa khớp tổng usage × giá; chưa có invoice/chi phí hosting/OPEX thực.
  Báo cáo phân biệt số đo, ngoại suy và giá đề xuất; không xác nhận lãi ròng.
- Dry-run, budget guard, WAV streaming/PCM duration, atomic write, đối chiếu receipt/
  audio provider/hash, tái tính báo cáo và Ruff đạt. Chưa micro/browser/DB end-to-end,
  benchmark Gemini hoặc đủ mẫu để công bố SLA. Không chạy lại API để kiểm tài liệu.
- Sau đo đã xóa 25 WAV, hai script benchmark/tái tính, vector và cache tạm.
  Theo yêu cầu dọn tiếp, đã xóa thêm 25 JSON log/receipt/manifest/snapshot/kết quả
  kiểm tra và thư mục đã rỗng. Giữ báo cáo chính, code/migration/test hồi quy;
  không còn audio hoặc file gốc để đối chiếu lại từng request. Không tạo log dọn mới.

### Thông báo cá nhân đa vai trò (2026-10-13)

- Bảng `notifications` tách biệt PlatformNotice/NoticeRead, FK kép chặn người gửi/
  người nhận khác tenant, index hộp thư và partial index chưa đọc. Migration
  `8cdfae97e99f` đã áp PostgreSQL local; Alembic check khớp model, dictionary đủ 51 bảng;
  upgrade/downgrade kiểm trong schema thử riêng, không hạ schema ứng dụng.
- Dispatcher gửi sau commit nghiệp vụ bằng transaction riêng: giao bài/nhắc bài,
  góp ý/chỉnh điểm → sale; khiếu nại → lead phụ trách còn hoạt động hoặc các lead
  còn hoạt động trong tenant; chấm thành công → sale. Retry phiên đã chấm không gửi
  lặp; chấm lỗi/bỏ qua không gửi thông báo kết quả. Lỗi ghi thông báo chỉ log loại lỗi,
  test tại cả năm nhánh giao bài/góp ý/chỉnh điểm/khiếu nại/chấm điểm vẫn lưu nghiệp vụ.
- API `/api/v1/notifications`: phân trang limit/offset, lọc unread, đếm tổng chưa đọc,
  PATCH từng mục và POST mark-all-read; luôn lọc tenant + recipient từ phiên xác thực,
  giữ thời điểm đọc đầu tiên, không nhận tenant/user làm bộ lọc từ client.
- Chuông có hai tab cá nhân/hệ thống, badge tổng chưa đọc, tải thêm, icon category,
  thời gian tương đối tiếng Việt. Click chỉ điều hướng nội bộ sau khi lưu đã đọc;
  BFF giữ token server, kiểm origin khi ghi. Làm mới khi mount/mở/focus/mỗi 60 giây,
  hủy request cũ; lỗi một nguồn không làm mất nguồn kia, giữ design token hiện có.
- 107 test backend hồi quy đạt; bộ cuối 31 test thông báo/service/schema đạt (có
  test trùng giữa hai lượt). 21 test frontend liên quan, Ruff, typecheck và build
  production đạt. Đã kiểm đọc/sửa chéo user/tenant, phân trang, retry và lỗi transaction.
  Chưa kiểm giao diện bằng browser hoặc deploy; không chạy Anti theo lựa chọn người dùng.
  Giao nhận best-effort: lỗi DB hoặc tiến trình dừng giữa hai commit có thể mất thông báo;
  chưa có outbox/retry bền vững, WebSocket/email/push.

### Lịch sử hội thoại của sale (2026-10-13)

- Trang `/trainee/lich-su` (menu **Kết quả → Lịch sử hội thoại**) liệt kê tối đa 60 phiên
  gần nhất của chính sale, lọc theo kênh tin nhắn/gọi điện, và hiện nguyên văn hội thoại
  sale ↔ khách AI theo persona, kèm điểm từng câu/bằng chứng/fact-check khi đã chấm.
  Dùng API sẵn có `GET /api/v1/trainee/sessions[/{id}]`, không đổi backend/schema.
  Báo cáo phiên có liên kết «Đọc nguyên văn hội thoại». Sale chưa nghe lại được ghi âm
  vì proxy `/api/session-audio` và API audio GET chỉ mở cho lead.
- `ChatTranscript` chuyển sang `components/app/` dùng chung lead/sale: gỡ lượt demo giả
  (#99) đang chèn vào trang thẩm định của lead, gỡ ô «Thêm nhận xét» chỉ lưu trên trình
  duyệt, đổi màu viết cứng sang token; khách hiển thị tên persona thay vì nhãn cố định.
- 4 test frontend mới, typecheck và build production đạt. Chưa kiểm bằng trình duyệt/dữ liệu thật.

### Căn lề tiêu đề khu công ty (2026-10-13)

- Header dùng cùng khung tối đa 1200px với breadcrumb/nội dung; sửa lệch 32px trên
  màn hình rộng. Mô tả tránh rơi một từ ở dòng cuối bằng `text-wrap: pretty`.
  CSS chỉ áp dụng khu công ty. 4 test overview đạt; Chrome kiểm lề desktop/mobile
  và không tràn ngang, ảnh `eval/ui/company-header-aligned.png`. Chưa build lại/deploy.

### Popup khi vượt hạn mức gói (2026-10-13)

- Bấm **Thêm người dùng** hoặc **Mở khóa** kiểm tra lại số tài khoản hoạt động bằng
  `/auth/quota` của chính người đăng nhập. Đủ/vượt hạn mức thì hiện popup trước thao tác;
  API ghi vẫn kiểm tra dưới khóa tenant để chặn hai yêu cầu đồng thời. Tài khoản bị khóa
  không tính vào hạn mức; lỗi 429 khi tạo/mở khóa giữ nguyên lý do, không đổi thành lỗi máy chủ.
- Popup chung cho hết dung lượng khi xem trước/lưu tài liệu (admin/lead), lưu ghi âm,
  hết phiên tháng khi bắt đầu chat/gọi, hết thời gian nhận giọng nói. Giữ lỗi tại chỗ và
  dữ liệu form; chỉ admin công ty có nút **Xem gói & nâng cấp**, lead xem hạn mức,
  sale được hướng dẫn liên hệ admin. Lỗi rate limit/provider/đối soát nội bộ không gợi mua gói.
- 37 test frontend, typecheck/build và Ruff đạt; 21 test backend tài khoản/usage/retention
  cùng lượt 14 test tập trung vào quota/storage/provider đạt (có test trùng giữa hai lượt).
  API xác nhận chặn tạo/mở khóa, chat/gọi trước AI, tài liệu không báo lưu thành công và STT
  trả 429; kiểm cả quota 0, đặt trước thời lượng và tài khoản khóa giải phóng chỗ.
  Chrome local xác nhận công ty đang dùng 15/15: bấm thêm mở popup và nút dẫn đúng
  trang Standard → Enterprise. Ảnh `eval/ui/quota-upgrade-dialog.png`.
  Chưa thử hết các popup dịch vụ khác bằng browser, chưa deploy hoặc mua/nâng gói thực tế.

### Đồng bộ giao diện quản trị công ty và animation (2026-10-12)

- Nội dung khu `/cong-ty` dùng nền trung tính, điểm nhấn teal và tiêu đề mới;
  làm rõ thẻ số liệu, bảng, bộ lọc, form, hộp thoại, dự án, chân dung khách và gói dịch vụ.
  Cấu hình chia hai cột trên desktop; thẻ số liệu hai cột trên mobile, bảng cuộn trong khung.
  Gói dịch vụ vẫn nằm trong menu **Tài khoản & công ty**.
- Navbar dùng lại giao diện chung với lead/sale: rộng 256px, màu, khoảng cách và
  nhận diện tài khoản theo `AppNav`. Theme `.company-console` chỉ bao cột nội dung,
  không truyền token hoặc style vào navbar desktop/mobile. Lượt sửa navbar: 11 test
  frontend và typecheck đạt; Chrome đối chiếu navbar sale đang mở (256px, active nâu).
  Chưa kiểm lại browser với tài khoản company_admin hoặc build production ở lượt sửa này.
- Template theo route chạy lại hiệu ứng xuất hiện lần lượt; biểu đồ cột mọc từ đáy,
  hộp thoại mở nhẹ, nút có phản hồi hover/nhấn/focus.
  CSS giới hạn trong `.company-console`, dùng token sẵn có, tắt chuyển động theo
  `prefers-reduced-motion`. Không thêm dependency hoặc đổi API/quyền/thao tác lưu.
- Sửa lớp hiển thị header công ty để thông báo nằm trên các thẻ có animation.
  Chrome desktop/mobile xác nhận popover không bị đè và nằm trong màn hình;
  ảnh `eval/ui/company-notification-fixed.png`, `eval/ui/company-notification-mobile.png`.
- 31 test frontend liên quan và typecheck đạt, gồm kiểm theme chỉ áp dụng company_admin;
  build production đạt. Chrome local kiểm các trang quản trị bằng dữ liệu thật, bộ lọc tài khoản,
  hộp thoại và menu gói; desktop/mobile không tràn ngang. Ảnh `eval/ui/company-admin-*.png`.
  Chưa deploy, chưa kiểm chế độ giảm chuyển động bằng thiết lập hệ điều hành;
  không gửi form ghi dữ liệu hoặc thanh toán trong lần kiểm giao diện này.

### Tổng quan công ty dạng biểu đồ (2026-10-12)

- `/cong-ty` có dải số liệu công ty, biểu đồ cột phiên luyện 14 ngày gần nhất theo UTC+7,
  biểu đồ vòng trạng thái chấm điểm toàn thời gian và hạn mức dịch vụ còn lại.
  Dữ liệu thật từ API; ngày thiếu phiên được điền 0, lỗi tải/chưa có phiên có trạng thái riêng.
  API analytics công ty thêm `daily_sessions`, cô lập tenant; analytics toàn hệ thống giữ contract cũ.
- Bỏ khối «Chức năng quản trị». Gói dịch vụ rời menu chính của admin công ty,
  chuyển vào **Tài khoản & công ty → Gói dịch vụ** ở cuối sidebar desktop và menu mobile.
  Quyền đăng ký/thanh toán và trang hạn mức của lead giữ nguyên.
- 9 test backend analytics/platform, 10 test frontend overview/billing, Ruff, typecheck
  và build production đạt. Chrome local kiểm dữ liệu thật, desktop/mobile không tràn ngang,
  mở được trang gói qua menu mới. Ảnh: `eval/ui/company-overview-redesign.png`,
  `eval/ui/company-overview-mobile.png`. Chưa deploy; không sửa dữ liệu khách hàng/gọi AI.

### Đăng ký gói Stripe và hạn mức công ty (2026-10-12)

- Admin công ty đăng ký Free/Standard/Enterprise ở `/cong-ty/goi-dich-vu`, thanh toán
  định kỳ qua Stripe Checkout, quản lý thẻ/hóa đơn/hủy cuối kỳ qua Customer Portal
  riêng do ứng dụng cấu hình. Lead xem gói và bốn hạn mức dịch vụ chung tại `/lead/goi-dich-vu`,
  không có nút đăng ký/quản lý thanh toán; BFF và backend chặn thao tác ghi của lead.
  Dung lượng hiển thị MB/GB, STT giờ/phút/giây, gồm đã dùng/hạn mức/còn lại.
  Hạn mức có thanh tiến độ và % đã dùng, vàng từ 80%, đỏ từ 100%; thanh không vượt
  khung khi usage vượt hạn mức. Không gán % cho chưa xác định/0 quota.
  Bốn hạn mức công ty/lead xếp thành bốn hàng dọc, ghi «x% đã sử dụng», làm tròn
  xuống số nguyên; dưới 1% hiển thị 0%. Mục không giới hạn cũng ghi «0% đã sử dụng»
  theo quy ước giao diện, chỉ hiển thị hạn mức một lần cạnh số đã sử dụng;
  không lặp trạng thái ở dòng còn lại. 11 test frontend và typecheck đạt, gồm biên
  0,4%/0,99%/1%. Chưa kiểm lại trình duyệt/build production/deploy sau lượt sửa nhãn %.
  Chrome lead desktop/mobile đã kiểm bố cục dọc ở lượt trước; ảnh `eval/ui/quota-vertical.png`
  còn nhãn cũ.
  Ngày «Kỳ mới» dùng chung được đưa lên đầu thẻ, chỉ hiển thị một lần;
  vẫn giữ ngày riêng nếu các metric thực sự có chu kỳ khác nhau.
  Bảng catalog chỉ hiển thị cho admin công ty; lead giữ số liệu hạn mức
  gói đang dùng và trạng thái gia hạn. 7 test frontend billing và typecheck đạt
  sau cập nhật UI này; chưa kiểm lại trình duyệt/build production.
  Từ `d9a6f10b7c42`, công ty/lead thấy quota riêng từng dịch vụ, không thấy USD và
  chi phí nội bộ. Migration `fef2d0eeb852` từng đặt Standard 10 giờ, Enterprise
  50 giờ STT/tháng; các trần này được khôi phục cùng quota TTS/kịch bản/ingestion,
  giữ usage và override của công ty. Tác vụ đồng thời vẫn là giới hạn platform.
  Kiểm tra lượt cập nhật này: 36 test backend billing/schema, 6 test frontend,
  typecheck, Ruff và Alembic check đạt; chưa kiểm lại trình duyệt/build production.
- Tái sử dụng bộ đếm/kiểm soát quota hiện có; tháng UTC, giữ override của platform,
  dữ liệu/usage công ty cũ. Công ty mới bắt đầu Free. Hết thời gian trả phí Stripe
  dùng hạn mức Free; không xóa dữ liệu hoặc tự khóa đăng nhập. Tài khoản hoạt động
  vẫn tính cả company_admin theo hệ thống hiện có.
- Backend kiểm chữ ký raw body/hạn 300 giây, tenant/customer/Checkout/subscription,
  giá đã chốt, tiền tệ và invoice đã trả đủ; redirect không cấp quyền. Khóa tenant
  và invoice reference chống cấp/ghi tiền lặp; đọc Stripe hiện tại chống event cũ.
  Đăng ký lại không bị webhook subscription cũ chiếm liên kết. Chặn purge khi Stripe
  chưa chấm dứt; không tự mở công ty bị platform khóa/hết hạn thủ công.
- Admin có thuê bao active đã trả tiền và chưa tắt gia hạn có thể nâng Standard
  lên Enterprise qua `POST /billing/upgrade`. Stripe Portal hiển thị chênh lệch theo
  thời gian còn lại và yêu cầu xác nhận; app chỉ cấp hạn mức mới sau hóa đơn đã trả đủ.
  Snapshot giá/price ID mới và cũ lưu ở `tenant_subscriptions.upgrade`, migration
  `13c393f3b580` đã áp DB local; mở lại luồng giữ giá đã chọn, không vô hiệu link cũ.
  Kiểm invoice proration, customer/subscription/item/giá/kỳ và chống ghi tiền lặp;
  giữ nguyên ngày hết kỳ, usage và đăng ký hiện có. Lead không được nâng cấp.
  83 test backend billing/platform/schema đạt; 37 billing cuối đạt sau sửa retry;
  23 test frontend billing/overview/notifications, Ruff/typecheck/build/Alembic check đạt.
  Chrome mở trang xác nhận Stripe sandbox thật, chưa bấm xác nhận/thu tiền/đổi gói;
  ảnh `eval/ui/billing-upgrade.png`, `eval/ui/billing-upgrade-stripe.png`.
  Chưa kiểm thanh toán nâng cấp end-to-end/deploy; không chạy Anti theo yêu cầu người dùng.
- Đã áp hai migration `7b981b4c2b54`, `3bc46207151e`, seed ba mã gói nếu chưa tồn tại;
  Alembic check và dictionary khớp 50 bảng. Backend toàn bộ 665 đạt/1 bỏ qua vision E2E;
  23 test billing cuối, 4 test BFF/return, Ruff/typecheck/build production đạt.
- Chrome local kiểm admin công ty và lead bằng dữ liệu thật; ảnh ở
  `eval/ui/billing-company.png`, `eval/ui/billing-lead.png`, `eval/ui/billing-plans.png`. Stripe test API tạo
  Checkout đúng 2.490.000 VND/tháng và Portal thật; Checkout test đã expire, customer
  test đã xóa, DB thử rollback; không nhập thẻ hoặc thu tiền. Key hiện ở test mode.
- Chưa có webhook Stripe đăng ký tới endpoint mới; cần listener local hoặc endpoint
  HTTPS production để tự nhận gia hạn. Có nút đối soát bằng Stripe API. Chưa kiểm
  thanh toán thẻ end-to-end/deploy/refund/dispute; hạ gói sau khi hủy và hết kỳ,
  chưa coupon/thuế/credit balance hay thêm các quyền tính năng quảng cáo trong báo cáo gốc.
  Cấu hình và giới hạn: `docs/BILLING.md`. Không chạy Anti theo lựa chọn người dùng.

### AI Tracing chỉ giữ số liệu kỹ thuật (2026-10-12)

- Gỡ ngăn Prompt/Phản hồi khỏi trang chi tiết; API danh sách/chi tiết không trả
  input/output, kể cả trace cũ, và không yêu cầu trường `io` từ Langfuse.
- Ngừng export nội dung LLM, tài liệu embedding, bản chép lời STT và text TTS;
  chỉ giữ metadata cho phép, token/chi phí/độ trễ/trạng thái/mã lỗi. Chặn nội dung
  cả khi vô tình truyền qua metadata; tên bước chỉ nhận danh sách kỹ thuật cho phép.
- Backend toàn bộ 642 test đạt/1 bỏ qua vision E2E; 15 test frontend liên quan,
  typecheck/build production và Ruff đạt. Chrome local
  tải lại chính trace cũ trong ảnh người dùng: đã bỏ Prompt/Phản hồi, vẫn giữ token,
  provider/model và metadata kỹ thuật. Ảnh: `eval/ui/platform-tracing-metadata-only.jpg`.
- Chưa deploy, chưa xóa nội dung cũ trong Langfuse; chủ project cần xử lý riêng.
  Không gọi AI trả phí hoặc thay đổi dữ liệu khách hàng trong lần sửa này.

### Biểu đồ sử dụng và chi phí (2026-10-12)

- Khối ba tab ở `/admin/su-dung` hiển thị thanh ngang theo công ty/dịch vụ và cột
  theo ngày UTC; chuyển được giữa chi phí đã định giá và lượt gọi. Trục ngày giữ
  khoảng cách thực, không tạo dữ liệu ngày thiếu; hiển thị đúng số nhỏ/0/dữ liệu rỗng.
- Giữ cảnh báo chưa định giá chung và theo từng công ty/dịch vụ; bảng đối soát cũ
  mở bằng «Xem bảng số liệu chi tiết». Dùng token màu hiện có, không thêm dependency/API.
- 14 test frontend liên quan, typecheck và build production đạt. Chrome local đã
  kiểm ba tab, đổi chỉ số, mở bảng chi tiết và bố cục desktop/mobile 390px với số
  liệu thật; đã trả viewport về mặc định. Ảnh: `eval/ui/platform-usage-charts.jpg`.
  Chưa deploy; không gọi AI hoặc sửa dữ liệu DB trong thay đổi giao diện này.

### Sửa lỗi đối soát Platform Admin (2026-10-12)

- Form hồ sơ không gửi retention khi không có trường nhập, giữ chính sách đang lưu.
  Bộ lọc usage/tracing giữ ngày UTC+7 và công ty; chọn nhanh 7/30 ngày đúng số ngày.
- Đơn giá gửi theo đúng đơn vị đang chọn, chặn giá dương làm tròn về 0, giới hạn
  form khớp schema; API kiểm đơn vị theo dịch vụ/provider. Gemini TTS dùng hai mẫu
  input/output token theo giá Google Standard trả phí kiểm ngày 12/10/2026:
  USD 0,50/1M input text token và USD 10/1M output audio token. Đã thêm hai đơn giá
  đúng vào PostgreSQL cùng hai audit nguồn Google; đọc lại sau commit và tự kiểm
  1.000 input + 2.000 output = USD 0,02050000. Dòng giá ký tự cũ giữ trong lịch sử,
  không dùng cho usage Gemini mới; không đổi cost/rates của usage đã ghi.
- Vận hành liệt kê thêm lượt thành công chưa định giá; owner/billing đối soát bằng
  USD Decimal/lý do qua API thật, refresh sau thành công và giữ lỗi trong modal.
  Sửa trạng thái thông báo chưa tới giờ, nhãn số dự án/hàng đợi và action audit;
  modal hiển thị before/after hoặc cặp giá trị theo trường, giữ metadata bổ sung.
- Tracing lọc marker DealMind/APP_ENV ở cloud và kiểm lại dữ liệu; loại child khác
  tenant root, lọc request/status trước limit, phân trang/giữ root tối đa 200 bước.
  Pending/token/thời gian thiếu không bị giả định success/0/hiện tại; lỗi HTTP cloud
  trả 503 thay vì 404. Provider chỉ export metadata kỹ thuật của LLM/embedding/STT/TTS;
  không xuất nội dung/khóa/audio binary/vector, SQL usage vẫn không lưu nội dung.
- Backend toàn bộ 639 đạt/1 bỏ qua vision E2E; bộ liên quan cuối 93 đạt.
  Frontend toàn bộ 110 đạt; bộ liên quan cuối 15 đạt; Ruff/typecheck/build production
  đạt. Langfuse thật đọc danh sách/chi tiết và bộ lọc pending/success/error thành công.
  Chưa kiểm UI browser vì công cụ lỗi request-header policy, chưa gọi AI trả phí,
  chưa deploy. Codex agent review chéo backend đã tìm và sửa lỗi cắt root; không có
  review Anti vì bridge local yêu cầu chấp thuận chế độ tự bỏ kiểm tra quyền.

### Liên thông dữ liệu tenant → platform (2026-10-11)

- Usage mới gắn request/actor/session/job từ context xác thực; STT/TTS kiểm phiên
  đang luyện thuộc sale trước provider. BFF production giữ token server, kiểm origin,
  truyền session/request ID; readiness voice truyền token. Không cần cờ demo cho STT/TTS.
- Audit tenant ghi cùng giao dịch cho hành động quản trị công ty/lead/sale; chỉ lưu
  ID, tên trường/role/request. Login/logout/đăng nhập sai/khóa và bảo mật có tenant.
  HTTP lỗi của user đã xác thực ghi độc lập; 500 trả thông báo chung và request ID.
- Quota dùng chung bộ đếm với chặn backend: dùng/giới hạn/còn lại/kỳ UTC ở tổng
  quan công ty và chi tiết platform. Storage lỗi hoặc lượt chưa định giá báo unknown.
- Scoring/index/scenario lưu DB snapshot/lịch sử/lần chạy, claim nguyên tử,
  heartbeat 30 giây/lease năm phút. Khởi động và mỗi 60 giây phục hồi queued;
  expired running thành failed và cập nhật lỗi nghiệp vụ, không tự chạy lại AI.
  Retry có lý do/giới hạn; scenario kiểm lại quyền lead/dự án. Platform không trả payload/result.
- Vận hành có tra request ID, lịch sử job, kết nối DH_live và health provider.
  DH_live POST/PATCH receipt sở hữu phiên, thời gian server quan sát qua heartbeat
  có giới hạn khoảng mất tín hiệu; không coi là chi phí avatar. Lỗi telemetry
  không chặn renderer local; có thể thiếu receipt khi mạng lỗi. Simli đã gỡ.
- Health OpenAI/Gemini/ElevenLabs gọi endpoint xác thực không sinh AI, timeout/cache
  60 giây và lịch sử mã lỗi. Chrome local: OpenAI/Gemini xác thực được; ElevenLabs HTTP401,
  cần kiểm key/quyền tài khoản nếu sử dụng. Không khẳng định hạn mức/model sẵn sàng.
- Onboarding chỉ tính sale trainee hoạt động/tài liệu ready; điểm platform chỉ lấy
  final; phiên đang luyện không nằm trong hàng chờ chấm. Sửa xưởng còn gắn sự kiện vào nút đã xóa.
- Migration autogenerate + đổi default DH_live đã áp local tới `db88ba7940fd`,
  dictionary khớp 49 bảng, alembic check sạch. Backend toàn bộ 628 đạt/1 bỏ qua (vision E2E cần bật riêng);
  có ca hồi quy lỗi HTTP, snapshot tenant và actor bị xóa. Frontend toàn bộ
  103 đạt, typecheck/build production đạt. Bằng chứng ở `eval/platform-*-final.txt`.
- Smoke web bằng tài khoản sale DEMO, phiên #3574: 11 lượt gọi thật thuộc customer/TTS/
  fact-check/embedding/grader, không có lỗi usage; job chấm điểm hoàn thành, điểm tạm 42/100,
  DH_live ghi nhận 60 giây quan sát. Platform đối chiếu được request/actor/session/job và
  trace evaluation 11 bước. Giữ dữ liệu demo để xem báo cáo; ảnh và ID ở
  [bằng chứng kiểm thử web](../eval/platform-web-smoke.md).
- Bảy lượt model `gpt-6-luna` chưa khớp bảng giá; USD 0.00852232 chỉ là phần đã định giá.
  Dữ liệu cũ không được tự suy request/actor/job; chưa thử STT/index/scenario toàn luồng,
  chưa deploy/đo tải. Không gửi thông báo thử hoặc purge khách thật.
  Codex tự triển khai theo yêu cầu, không có review độc lập Antigravity cho thay đổi này.
  Chi tiết: [API/vận hành](PLATFORM_ADMIN_OPERATIONS.md#dữ-liệu-nghiệp-vụ-và-api-hỗ-trợ).

### Giao diện quản trị platform (2026-10-11)

- Khung platform dùng nền trung tính, menu đang chọn nhấn teal, tiêu đề và khoảng
  cách rõ hơn; CSS bổ sung chỉ áp dụng cho vai trò admin. Có hiệu ứng xuất hiện
  nội dung/hộp thoại ngắn, tôn trọng `prefers-reduced-motion`.
- Dashboard lấy số liệu backend, bỏ MRR/lợi nhuận suy đoán và fallback mẫu của
  biểu đồ/dịch vụ/lượt gọi; phân biệt lỗi tải với dữ liệu rỗng. Biểu đồ có bảng
  số liệu theo ngày cho bàn phím và màn hình nhỏ; giữ cảnh báo lượt chưa định giá.
- Danh sách công ty có tìm kiếm được gắn nhãn, nút bảng/thẻ có trạng thái chọn,
  thống kê ghi rõ phạm vi danh sách, thẻ mobile gọn và phân trang đúng khi rỗng.
  Token chưa có trên tracing hiển thị dấu gạch, không giả định bằng không.
- Đã kiểm Chrome desktop và mobile 390px/320px: dashboard, tìm kiếm không có kết
  quả/đặt lại, chuyển bảng/thẻ bằng Enter, chi tiết công ty, mở/đóng dialog bằng
  Escape, sử dụng AI và tracing thiếu khóa. Không thử thao tác ghi dữ liệu thật.
- Typecheck, build production và 5 test render dashboard/tracing đạt. Biểu đồ có
  dữ liệu được kiểm bằng fixture; sau smoke web phiên #3574, local có 11 lượt usage thật
  của DEMO hiển thị trên dashboard và trang sử dụng/chi phí.
  LangSmith cloud đã kiểm gửi/đọc metadata bằng trace smoke ở mục dưới.
  Ảnh desktop: `eval/ui/platform-admin-desktop.jpg`. Chưa deploy.

### AI Tracing qua Langfuse Cloud (2026-10-11)

- `/admin/ai-tracing` đọc Langfuse Cloud thật (EU Region: `https://cloud.langfuse.com`) qua backend:
  lọc công ty, phiên, request ID, trạng thái và ngày; chi tiết các bước cha/con, độ trễ, provider/model,
  lượng token, chi phí ước tính nếu đủ giá và mã lỗi. API/UI không trả Prompt/Phản hồi,
  kể cả trace cũ; export mới chỉ có metadata kỹ thuật theo danh sách cho phép.
- Chỉ owner/support được truy cập, kể cả qua API.
- Trace bao phủ practice, classification/RAG/fact-check, hậu kiểm/chấm điểm, lập chỉ mục,
  scenario và provider LLM/embedding/STT/TTS. Hậu kiểm/lập chỉ mục tạo root riêng; context tenant/session
  được giữ qua thread pool và các node LangGraph song song.
- Backend sinh `X-Request-ID`; proxy practice giữ header và đưa mã vào lỗi hỗ trợ.
  Trace được giới hạn theo tenant/session và `APP_ENV`. Sổ usage DB vẫn là nguồn đối soát quota/chi phí.
- Giao diện có nút «Mở Langfuse Cloud» chuyển nhanh sang console chuyên sâu của Langfuse.
- Nạp khóa Langfuse Cloud EU thật vào `.env`; đã chạy thử nghiệm thực tế gửi trace và đọc ngược
  thành công từ API Langfuse Cloud. Backend và frontend test suite đều đạt 100%.

### Chuông thông báo trong ứng dụng (2026-10-11)

- Thay banner bằng chuông bên phải, cùng hàng tiêu đề trang/tab; không có toolbar
  riêng. Áp dụng platform, quản trị công ty, lead và sale, gồm trang tài liệu/xưởng/
  phòng luyện riêng. Có số chưa đọc, chi tiết, đánh dấu tất cả, rỗng/lỗi/tải lại,
  Escape/trả focus, đóng ngoài và animation tôn trọng reduced motion.
- BFF `GET /api/notices` giữ token trên server; backend suy ra tenant và lọc thời gian/
  phạm vi, trả tối đa 20 thông báo đang hiệu lực. Làm mới khi mở/focus/quay lại tab
  và mỗi 60 giây lúc tab hiển thị. Trạng thái đọc lưu PostgreSQL theo user/tenant,
  đồng bộ sau làm mới; POST từng mục/tất cả idempotent, chỉ đổi UI sau backend xác nhận.
  Platform xem số tài khoản đang hoạt động đã đọc/chưa đọc. Chưa có WebSocket/email/push.
- 21 test frontend (8 thông báo, 5 dashboard/tracing, 2 tài liệu, 6 luyện thoại),
  2 test backend thông báo/isolation, typecheck/build production đạt. Chrome kiểm
  số chưa đọc/đọc từng mục/tất cả/lưu sau reload riêng ba vai trò tenant bằng fixture
  local cô lập (đã xóa). Sau sửa vị trí, kiểm platform/công ty cùng hàng tiêu đề,
  trang có nút thao tác, panel mobile 390px/320px và Escape. Card vận hành cũ còn tràn
  ngang nhẹ ở 320px; tiêu đề/chuông/panel nằm trong viewport. Ảnh:
  `eval/ui/tenant-notifications-desktop.jpg`, `eval/ui/tenant-notifications-mobile.jpg`.
  Không phát thông báo thử tới công ty thật; chưa deploy.

### Quản trị nền tảng multi-tenant (2026-10-11)

- Console backend + frontend thật: tìm kiếm/lọc/phân trang công ty, hồ sơ liên hệ,
  dùng thử/ngày sử dụng/hết hạn/tạm ngưng/kết thúc, lý do và onboarding theo dữ liệu DB.
- Gói, quota mặc định/ghi đè/cộng thêm có hạn; chặn backend theo tài khoản hoạt động,
  dung lượng MinIO, phiên/tháng, giây STT/tháng, tác vụ AI đồng thời và ngân sách USD.
  Dọn phiên cũ vẫn giữ số lượt đã dùng. Khóa công ty thu hồi phiên; mở lại không phục hồi token cũ.
- Theo dõi LLM/embedding/STT/TTS: event metadata bền độc lập giao dịch nghiệp vụ,
  giá Decimal chụp lúc gọi, tổng hợp SQL theo công ty/dịch vụ/ngày, p95/lỗi/cảnh báo.
  Chi phí chưa có giá hoặc chưa có lượng provider được đánh dấu chưa định giá;
  ngân sách có cấu hình sẽ chặn khi thiếu giá hoặc cần đối soát, không giả định miễn phí.
- Vận hành: kiểm DB/MinIO thật, provider phân biệt có cấu hình với đã kiểm kết nối;
  xem ID/trạng thái tác vụ và lỗi, retry có lý do/tối đa ba lần mỗi giờ, tra event ID,
  đối soát chi phí có nhật ký. Admin hệ thống không xem tài liệu hoặc hội thoại tenant.
- Bảo mật: hạn chế đăng nhập sai; đổi mật khẩu/thu hồi phiên cá nhân; liên kết
  kích hoạt một lần 24 giờ, cấp lại hủy liên kết cũ. Production từ chối mật khẩu
  demo công khai; tài khoản bị yêu cầu đổi mật khẩu phải hoàn tất trước khi vào nghiệp vụ.
- Đã gỡ MFA theo yêu cầu ngày 2026-10-11: đăng nhập chỉ dùng email/mật khẩu, không
  còn mã TOTP/khôi phục, thiết lập MFA hay cột MFA trong đội platform. Backend bỏ
  yêu cầu MFA cả production; tài khoản từng bật MFA không cần mã hoặc khóa giải mã
  cũ để đăng nhập/đổi mật khẩu. Giữ các cột DB cũ, không xóa dữ liệu hay sửa migration.
  Cấu hình `AUTH_MFA_KEY`/`AUTH_REQUIRE_ADMIN_MFA` không còn hiệu lực.
- Phân quyền platform owner/support/billing/viewer, bảo vệ owner cuối và chống tự
  khóa/hạ quyền; nhật ký toàn nền tảng; thông báo trong ứng dụng theo thời gian/tenant.
- Thanh toán và gia hạn thủ công có mã chống trùng, tiền nguyên đồng/cent. Báo cáo
  backup/kiểm khôi phục là bằng chứng do operator ghi, không tự tuyên bố đã backup.
- Retention mặc định tắt; CLI bảo trì mặc định xem trước. Yêu cầu xóa công ty có xác
  nhận tên, lý do, chờ ít nhất bảy ngày và hủy trước hạn. Purge kiểm namespace MinIO,
  kho studio và tenant, chặn khi còn job chưa đối soát; giữ tombstone/audit/tài chính.
- Migration local tới `db88ba7940fd` (49 bảng); `alembic check` và
  dictionary/model khớp. Frontend typecheck/build đạt; đã mở các trang công ty,
  quota, sử dụng, gói, vận hành, nhật ký, thông báo, đội platform và bảo mật bằng Chrome.
- Cần cấu hình giá/quota thật và lịch backup/bảo trì tại môi trường
  triển khai. Chưa nối SMTP/cổng thanh toán hoặc xóa dữ liệu khách thật để nghiệm thu;
  đã gọi AI thật bằng phiên DEMO #3574. Xem [PLATFORM_ADMIN_OPERATIONS.md](PLATFORM_ADMIN_OPERATIONS.md).

### Hạ tầng và backend

- Công cụ local: đã khôi phục Antigravity MCP từ gói `mcp-team-2026-10-01`:
  bốn runtime script, ba test, hướng dẫn và cấu hình riêng P-048, đều Git ignored.
  Codex nhận server `enabled`; 13 test offline/Windows và live MCP đọc commit đạt.
  Runtime gói tự duyệt công cụ Anti; MCP vẫn dùng `writes` vì auto-review từ chối
  tự duyệt MCP lâu dài. Phiên Codex đang mở cần nạp lại kết nối để có tool mới.
- FastAPI cung cấp health check, `GET /api/v1/ping`, API chat mẫu, trạng thái
  agent và fact-check. Ping backend (`/api/v1/ping`) và frontend (`/api/ping`) trả `version` =
  git SHA lúc build image trên VM (build arg `APP_VERSION` = `TAG` của `deploy.sh`), local là `dev`.
- OpenAI mặc định dùng `gpt-4.1-mini` cho cả năm vai kịch bản (trích claim,
  dựng cây, chấm điểm, khách AI, điều hướng) và fact-check. `MODEL_NAME` và
  `SCENARIO_*_MODEL` vẫn cho phép ghi đè. Đã kiểm API thật hội thoại JSON và
  schema `Decision` bằng dữ liệu giả; chưa đo chất lượng trên tập hội thoại lớn.
- Client kịch bản nhận diện `gpt-6-luna` khi ghi đè model từng vai: gửi mức suy luận
  theo vai, chỉ gửi temperature tùy chỉnh khi mức suy luận là `none`. API thật cho
  khách AI và điều hướng đã trả lời thành công bằng dữ liệu giả.
- Object storage MinIO (`src/backend/services/storage.py`) là nơi lưu duy nhất cho
  file tải lên; không còn lưu file người dùng trên đĩa local. Service `minio` trong
  Compose (image `pgsty/minio` vì `minio/minio` đã gỡ khỏi Docker Hub), `./dev.sh`
  tự bật; backend tạo bucket `MINIO_BUCKET` khi khởi động. Khoá object luôn là
  `<uploads|originals|staging|audio>/<sha256 tenant>/...`, kiểm định dạng trước mọi
  thao tác. MinIO tắt thì API trả 503 (timeout kết nối 3 giây, thử lại 2 lần).
- Xác thực thật: `POST /api/v1/auth/login|logout`, `GET /api/v1/auth/me`.
  Mật khẩu băm scrypt, phiên lưu bảng `auth_sessions` (chỉ giữ SHA-256 của token,
  hạn 8 giờ), đăng xuất thu hồi token. Không có tự đăng ký (đã bỏ `/register`):
  quản trị hệ thống cấp tài khoản quản trị công ty, quản trị công ty cấp tài khoản lead/sale qua
  `/api/v1/admin/users`. `python -m backend.db.seed` tạo tenant `DEMO` + 4 tài khoản demo (trainee,
  lead, `quantri@dealmind.vn` quản trị công ty, `admin@dealmind.vn` quản trị hệ thống).
  `python -m backend.db.demo_seed` tạo dữ liệu demo cho các màn quản trị công ty
  (tài khoản, nhóm, dự án, 13 tài liệu RAG thật + 1 tài liệu lỗi, chân dung khách,
  khung đánh giá 2 phiên bản, cấu hình) qua chính service quản trị, chạy lại không trùng.
- Quản trị tài khoản: `GET|POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/{id}`,
  `POST .../reset-password` — chỉ quản trị công ty (`company_admin`), chỉ trong công ty của
  tài khoản đó; cấp được trainee/lead/company_admin, không cấp được `admin`, không thấy hay sửa
  tài khoản quản trị hệ thống. Tạo, sửa tên/email, gán vai trò, khoá/mở khoá, đặt lại mật khẩu; thao tác nào cũng ghi
  `audit_log` và thu hồi phiên của người bị tác động khi cần.
- Hai tầng quản trị (migration `0009`): `admin` = quản trị hệ thống, `company_admin` = quản trị nội bộ một
  công ty; bỏ cờ `users.is_tenant_owner` (lead từng là «người phụ trách» trở lại lead thường).
- Quản trị nền tảng (`src/backend/api/platform.py`, `services/platform.py`):
  - Admin hệ thống quản lý danh sách công ty qua `GET|POST /api/v1/platform/tenants`, kích hoạt/đình chỉ (`PATCH .../{id}`). Đình chỉ công ty lập tức thu hồi toàn bộ phiên đăng nhập của thành viên và chặn API fact-check.
  - Khởi tạo công ty nguyên tử: tạo tenant kèm tài khoản quản trị công ty đầu tiên (`admin_email/admin_name/admin_password`), cấu hình khung rubric mặc định và cài đặt tenant.
  - Tài khoản quản trị công ty: `GET|POST /api/v1/platform/tenants/{id}/admins`, `PATCH .../admins/{user_id}` (tên, email, khoá/mở), `POST .../reset-password`; chỉ chạm vai trò `company_admin`. Thao tác ghi `audit_log` của công ty đó với operator metadata (`id`, `home_tenant_id`) và `actor_id = None`.
  - Quản trị hệ thống **không** đọc/ghi dữ liệu nội bộ công ty: `/api/v1/admin/*` và `/api/v1/projects` trả 403 cho `admin`; đã bỏ header `X-Tenant-ID`. Công ty luôn suy ra từ tài khoản đăng nhập.
  - Frontend quản trị hệ thống: `/admin` (tổng quan nền tảng), `/admin/cong-ty` (danh sách, tạo/khoá công ty), `/admin/cong-ty/<mã>` (trạng thái, số đếm, tài khoản quản trị công ty: thêm, khoá/mở, đặt lại mật khẩu).
  - Frontend quản trị công ty: đăng nhập `company_admin` vào thẳng `/cong-ty` — giao diện quản trị nội bộ của đúng công ty tài khoản thuộc về (`/auth/me` trả thêm `tenant_name`, thanh trên hiện tên công ty): tổng quan (`GET /api/v1/admin/company`), tài khoản, đội nhóm, dự án, tài liệu, kịch bản, khung đánh giá, chất lượng, nhật ký, cấu hình. Không có URL hay header nào chọn được công ty khác.
  - Phân quyền nội bộ công ty: quản trị công ty quản lý nhóm, danh mục, phân công nhóm vào dự án (`PUT /api/v1/admin/teams/{id}/projects`) và thấy mọi dự án của công ty. Lead chỉ quản lý các nhóm do mình làm trưởng nhóm.
  - Tách dashboard theo đối tượng: Admin hệ thống xem `/api/v1/platform/dashboard` (tổng công ty, trạng thái dịch vụ, mức sử dụng); quản trị công ty xem `/api/v1/admin/analytics`; lead xem `/api/v1/lead/team` theo nhóm; Sale xem `/api/v1/trainee/progress`.
  - Khép kín luồng đào tạo: Lead chọn tài liệu dự án → công bố kịch bản (lưu snapshot `artifact` bất biến) → giao bài cho sale (ghim `scenario_version_id`) → sale luyện tập → hệ thống chấm điểm 4 trục dựa trên phát ngôn thực tế, phạt lỗi thông tin có dẫn chứng tài liệu, xếp vào hàng đợi duyệt → lead review, sửa điểm, gửi góp ý → sale nhận phản hồi và xem báo cáo chi tiết.
- Quản trị danh mục (`src/backend/api/admin.py`, `services/admin.py`), chỉ quản trị công ty,
  chỉ trong tenant được phân quyền, mọi thao tác ghi đều vào `audit_log`:
  - `/api/v1/admin/teams`: tạo, đổi tên, đổi/bỏ trưởng nhóm (phải là lead đang
    hoạt động), xoá nhóm (thành viên về «chưa gán»), gán/gỡ thành viên.
  - `/api/v1/admin/projects`: tạo (mã = `project_id` của RAG), sửa tên/trạng thái,
    xoá khi chưa có tài liệu/kịch bản/chân dung; độ phủ chỉ tính tài liệu đã lập chỉ mục.
  - `/api/v1/admin/documents`: danh sách kèm số đoạn đã lập chỉ mục; sửa loại, bắt
    buộc đọc, thời gian đọc, tóm tắt; xoá khỏi kho (xoá theo đoạn). Chưa có tải lên.
  - `/api/v1/admin/personas`: CRUD chân dung khách; xoá bị chặn khi đã có phiên luyện.
  - `/api/v1/admin/rubric`: lưu tạo bản nháp (1–30 tiêu chí, tổng trọng số 100),
    áp dụng/dùng lại riêng; có nhập tài liệu và chấm thử, không sửa đè lịch sử.
  - `/api/v1/admin/settings`: đọc (mặc định trùng `server_default`) và sửa các cột
    của `tenant_settings`.
  - `GET /api/v1/admin/audit`: nhật ký chỉ đọc, lọc theo loại.
- Trưởng nhóm (`src/backend/api/lead.py`, `services/lead.py`), chỉ vai trò lead,
  chỉ sale thuộc các nhóm mình làm trưởng nhóm:
  - `GET /api/v1/lead/team`: điểm hiện tại (TB 5 phiên gần nhất, ưu tiên điểm đã
    chốt), điểm từng trục, phiên/tuần, lỗi thông tin 30 ngày, trạng thái, chứng nhận.
  - `/api/v1/lead/queue` + `POST .../approve`: hàng đợi mở; giữ điểm máy → chốt điểm,
    đóng mục, ghi `audit_log` (khiếu nại ghi loại `appeal`).
  - `/api/v1/lead/sessions[/{id}]` + `POST .../review`: hội thoại, điểm trục, bằng
    chứng, fact-check, điểm từng câu của sale (`session_turns.score`, NULL = chưa chấm);
    sửa điểm bắt buộc lý do → `score_overrides`, tính lại điểm tổng (giữ phần máy trừ),
    chốt điểm, góp ý kèm theo.
  - `/api/v1/lead/feedback`: góp ý đã gửi, thống kê sửa điểm 30 ngày, gửi góp ý mới.
  - `/api/v1/lead/assignments`: giao kịch bản đã duyệt cho một/nhiều sale, tiến độ
    tính từ phiên gắn bài, đóng bài, «nhắc» = gửi một góp ý.
  - `/api/v1/lead/scenarios`: kịch bản dùng chung + của nhóm (kể cả lưu trữ), phiên bản
    đang dùng/mới nhất, số phiên của nhóm, bài đang mở (mọi nhóm); `PATCH` đổi tên/phạm vi,
    `archive`/`restore`. Kịch bản dùng chung chỉ người tạo sửa; còn bài mở thì không lưu
    trữ được. Ghi `audit_log`.
  - `/api/v1/lead/candidates` + `POST .../{id}/approve`: sale đang hoạt động chưa có
    nhóm (admin cấp chưa gán nhóm); lead nhận vào nhóm mình, tuỳ chọn ngày vào làm, ghi `audit_log`.
  - `/api/v1/lead/certifications`: 4 tiêu chí (3 phiên gần nhất đạt ngưỡng, không lỗi
    thông tin, có phiên được người duyệt, đọc đủ tài liệu bắt buộc còn hiệu lực); cấp khi đủ, thu hồi.
- Nạp tài liệu cho lead qua `/api/v1/lead/documents`: xem trước PDF có chữ/TXT/Markdown
  (tối đa 10 MB), sửa nội dung, lưu phiên bản/ngày hiệu lực vào `documents` và audit.
  Văn bản đã duyệt lưu trong MinIO (`uploads/<tenant>/<id>.md`, `source_path` là khoá);
  file gốc lúc xem trước giữ tạm ở `staging/` (dọn sau 1 ngày khi khởi động), lưu tài
  liệu thì chuyển sang `originals/` (`documents.original_path`, migration 0008) và mở
  lại qua `GET .../{project}/{doc}/original` — mặc định `inline` (xem ngay trên web),
  `?download=1` để tải về; nút «Xem file gốc» mở trình xem trong portal. Mã tải lên gắn hash
  tenant nên không dùng được file của tenant khác. Xoá tài liệu dọn cả hai object.
  Worker nền đọc văn bản từ MinIO, dùng parser/embedding
  RAG hiện có, ghi `doc_chunks` và trạng thái ready trong cùng giao dịch. Lỗi cho thử
  lại; restart chuyển tác vụ dở sang lỗi để không quay loading mãi. MinIO tắt thì
  xem trước/lưu/xem nội dung trả 503, worker báo lỗi kho lưu trữ.
  Fact-check chỉ truy xuất tài liệu ready; nguồn xưởng lấy đúng tài liệu ready, có
  embedding hiện hành và còn hiệu lực trong tenant. Backend legacy bảo vệ namespace
  cây tải lên bằng bearer lead, kể cả gọi trực tiếp hoặc dùng bí danh tên kho.
- Soát tài liệu dự án cho lead (`services/document_insights.py`, quy tắc từ khóa có dấu, không gọi model):
  backend và giao diện Lead đã nối lại API soát/gợi ý ngày 14/10, tại tab Tài liệu của dự án.
  xem trước gợi ý loại tài liệu kèm độ tin cậy và căn cứ (chọn sẵn khi tin cậy vừa/cao), cảnh báo tài liệu
  không liên quan tới loại sản phẩm của dự án hoặc nhắc dự án khác trong công ty (`POST .../preview?project_id=`);
  `GET /api/v1/lead/documents/review/{project}?on=` trả loại sản phẩm và báo loại bắt buộc còn thiếu theo loại sản phẩm
  (bất động sản: bảng hàng, chính sách bán hàng, pháp lý; nên có: vay, quy trình — xem mục 2026-10-15 cho xe và
  sản phẩm khác), loại chỉ còn bản hết hạn/chưa hiệu lực, tài liệu có nội dung khác loại
  đã chọn hoặc không liên quan (đọc từ đoạn đã lập chỉ mục). Độ phủ chỉ tính một loại là «có» khi nội dung tài
  liệu đó liên quan và đúng loại (file không liên quan gán «Pháp lý», bảng hàng dự án khác không làm báo «đủ»),
  kèm «có thể đã có» cho tài liệu gán nhầm loại. Tài liệu đang xử lý tạm tính theo loại
  đã chọn, chỉ soát nội dung sau khi lập chỉ mục xong. Chỉ gợi ý: không tự sửa loại
  của tài liệu đã lưu, không chặn lưu/giao bài.
  Báo cáo 12 trường hợp và hệ quả khi thiếu tài liệu: `eval/results/document_insights/REPORT.md`.
- Sale tập sự (`src/backend/api/trainee.py`, `services/trainee.py`), chỉ vai trò trainee,
  chỉ dữ liệu của chính người đăng nhập (không nhận user_id từ request):
  - `/api/v1/trainee/feedback` (+ `/{id}/read`, `/read-all`): góp ý nhận được, đánh dấu đã đọc.
  - `/api/v1/trainee/documents[/{project}/{id}]` + `POST .../read`: tài liệu còn hiệu lực của
    dự án chưa đóng; nội dung ghép từ các đoạn đã lập chỉ mục; đánh dấu đã đọc (`document_reads`).
  - `/api/v1/trainee/sessions[/{id}]` + `POST .../appeal`: báo cáo phiên (có gợi ý viết lại, lead
    không thấy); khiếu nại trong 14 ngày → mục `appeal` trong hàng đợi lead, ghi `audit_log`.
  - `GET /api/v1/trainee/progress`, `/certifications` (cùng cách tính với lead), `/catalog`
    (chân dung khách + thành tích + bài được giao), `/assignments`.
  - `GET /api/v1/trainee/path` + `POST /lessons/{id}/complete`: lộ trình theo chặng (xong / đang
    học / khoá), bài gắn tài liệu xong khi đã đọc; chặng khoá không đánh dấu được.
  - `POST /api/v1/trainee/practice-sessions` (+ `/{id}/turns`, `/{id}/end`): lưu phiên luyện —
    mở phiên trên kịch bản đang dùng của dự án (tự gắn bài được giao), ghi từng lượt nói, kết
    thúc (không có lượt sale thì thành «bỏ dở»). Chưa có điểm; hai phòng AI dùng API practice-chat bên dưới.
  - `POST /api/v1/trainee/practice-chat/start|{id}/turn|{id}/end`: phòng text chọn
    persona DB, ghim dự án/ngày/persona/cây đã duyệt và channel chat/voice, Sale mở lời trước rồi sinh lời khách bằng LLM với
    chỉ thị trả lời tiếng Việt. Chia **hai tiến trình độc lập**:
    (1) thời gian thực — mở phiên dựng «tờ phao» (`backend/services/cheat_sheet.py`: claim
    kịch bản đã duyệt còn đúng phiên bản tài liệu + dòng số liệu/chính sách của tài liệu hiệu lực
    ngày phiên, xen kẽ từng tài liệu, tối đa 8.000 ký tự, không gọi model) lưu ở
    `settings.cheat_sheet`; mỗi lượt chỉ gọi khách AI với tờ phao trong system prompt (không
    classifier/RAG/fact-check), phản hồi lượt không còn `fact_check`; model lỗi không ghi lượt dở.
    (2) hậu kiểm nền — `/end` trả ngay `scoring_status=pending` và xếp hàng
    (`backend/services/evaluation.py`, 2 luồng, 4 lượt sale song song): phân loại + RAG fact-check
    từng lượt sale có citation (lỗi phân loại vẫn kiểm), kiểm bằng code số liệu khách AI nêu phải
    có nguồn (`settings.evaluation`), rồi chấm 4 trục + điểm từng lượt sale (`session_turns.score`)
    theo rubric ghim lúc mở phiên. Lỗi chuyển `error`, giữ hội thoại, gọi lại `/end` để chấm lại
    (không fact-check lại); khởi động lại máy chủ thì xếp lại phiên còn `pending`.
    Bearer trainee và API key phải cùng tenant. Thiếu rubric đang dùng thì không mở phiên.
    OpenAI dùng Structured Outputs theo schema `Grade`, vẫn kiểm tra trích dẫn đúng lượt sale.
- `./dev.sh` chạy nền PostgreSQL 16 + pgvector và MinIO bằng Docker (không tự mở
  Docker Desktop), áp `alembic upgrade head`,
  rồi chạy backend bằng `.venv` + uvicorn (reload qua `watchfiles`, vì `uvicorn --reload`
  treo trên Windows khi chạy nền) và frontend bằng
  `npm run dev`. Script dừng tiến trình/container khác đang giữ cổng 3000, 8000,
  5433, 9000, 9001 trước khi chạy; không dừng được thì backend/frontend chạy ở cổng trống
  kế tiếp và Next.js được trỏ đúng cổng backend. Log tiến độ theo bước, tiếng Anh. Service `backend` trong Docker Compose vẫn còn
  nhưng `dev.sh` không dùng; pgAdmin là dịch vụ tùy chọn.
- RAG đọc Markdown có front matter, chia đoạn, tạo embedding bằng OpenAI
  `text-embedding-3-small` với `dimensions=1024`, khớp schema pgvector hiện có,
  dùng `OPENAI_API_KEY` ở backend. Nhúng nguyên văn truy vấn, lọc theo tenant,
  project, ngày hiệu lực và model; không trộn vector Qwen cũ. SDK timeout 30 giây,
  tối đa 2 lần retry; lỗi API chuyển thành RuntimeError để fact-check trả 503.
  Log INFO ghi thời gian và trạng thái từng bước `classifier`, `embedding`,
  `rag_db`, `fact_check_llm`, `customer`, không chứa nội dung hay khóa.
  Không còn warmup API khi khởi động hoặc yêu cầu Ollama trong Compose/dev.sh.
- CLI hỗ trợ khởi tạo schema, ingest, search, eval và `reembed --tenant-id <tenant>`:
  tạo lại vector cũ của tài liệu ready, giữ chunk ID/nội dung/trích dẫn, rollback
  toàn bộ tenant nếu lỗi và bỏ qua vector đã dùng model hiện tại khi chạy lại.
  DB local vẫn có 80 chunk Qwen của DEMO/BENCHMARK_DEMO, đã đối chiếu khớp bộ
  mock-documents; chưa chuyển vì automatic approval review yêu cầu người dùng
  cho phép gửi chính nội dung này đến OpenAI. API thật đã kiểm tra bằng câu tổng hợp.
- Schema ứng dụng code-first: 33 bảng khai báo bằng model SQLAlchemy
  (`src/backend/db/models/`), migration Alembic `0001` (baseline RAG) và `0002`
  (toàn bộ bảng ứng dụng + trigger nghiệp vụ), `0003` (`auth_sessions`); đã áp vào
  DB dev `p-048-db-1`, `alembic check` khớp. API auth và quản trị đọc/ghi
  `users`, `auth_sessions`, `teams`, `projects`, `documents`, `customer_personas`,
  `rubric_versions`, `rubric_axes`, `tenant_settings`, `audit_log`; API lead đọc
  phiên luyện, điểm, bằng chứng, fact-check và ghi `score_overrides`, `review_queue`,
  `feedback`, `assignments`, `certifications`. API trainee đã có code tạo phiên/lưu
  lượt/kết thúc; hai phòng text/gọi dùng chung practice-chat để ghi phiên/lượt/fact-check thật.
  API và UI trainee đã đọc/cập nhật lộ trình.
- Catalog sale đã có 36 tổ hợp từ cùng bộ sinh `scenario.personas` của xưởng lead
  (4 phong cách × 3 ý định mua × 3 mối quan tâm), dùng chung cho text và gọi.
  `backend.db.seed_persona_matrix` bổ sung qua service admin, đúng tenant và có
  audit; UUID ổn định theo tenant/tổ hợp nên chạy lại không tạo trùng, không ghi đè
  sửa đổi/vô hiệu hóa. Seed demo gọi cùng hàm. Hồ sơ gồm hoàn cảnh, cách nói,
  ý định và băn khoăn được đưa vào prompt LLM và chụp lại trong phiên; không đổi
  schema DB. Catalog trả các đặc điểm công khai và ba tọa độ ma trận để chọn
  khách; không trả mục tiêu thầm kín. DB dev DEMO đã thêm 36, giữ 3 persona cũ.
- Fact-check dùng OpenAI hoặc Gemini theo `LLM_PROVIDER`, chỉ chọn bằng chứng trong các chunk đã truy xuất và trả
  verdict `CORRECT`, `INCORRECT`, `NOT_FOUND` hoặc `UNVERIFIABLE`.
  OpenAI nhận chỉ thị JSON và schema `Decision`; đã kiểm thử API thật bằng tài liệu giả,
  chưa nghiệm thu OpenAI với tài liệu dự án thật.
- API fact-check ánh xạ API key riêng sang tenant, từ chối cấu hình khóa yếu hoặc
  dùng chung giữa tenant.
- API `/api/scenario/*` dựng cây từ tài liệu, đo cổng duyệt, lưu phiên bản và
  chạy hội thoại AI theo persona; API lượt nói và voice hỗ trợ VAD, ASR và TTS.
- Khuôn mặt khách trong cả phòng chat/gọi dùng DH_live_mini local, thay đường
  gọi Simli. Model WASM + avatar theo persona ghim
  upstream `4467e97`; không cần key hoặc GPU NVIDIA mạnh, vẫn cần WebGL2 và
  HTTPS/localhost. Giọng TTS DealMind → WAV PCM16 mono 16 kHz → iframe cùng
  origin, phát Web Audio và ghép môi tại trình duyệt; giữ dịch vụ/chi phí AI,
  ASR và TTS hiện có. Không gửi camera/micro/secret đến DH_live. Kiểm origin,
  nguồn frame, mã kết nối/câu; cắt lời huỷ tiếng/môi, kết thúc unload model,
  lỗi avatar có dự phòng giọng/chữ, autoplay bị chặn có nút bật âm thanh.
  Phòng gọi đợi iframe mount rồi mới tải avatar; ref bị tháo/gắn tạm trong
  React Strict Mode không còn dừng avatar và làm khung trống. Test tái hiện
  lỗi trước sửa; Chrome kiểm luồng mount phòng gọi, phát WAV Việt, dừng và
  mở lại đều đạt. Theo yêu cầu chủ máy, renderer ghép pixel gốc vào vùng logo
  MatesX (64×18 tại 100,138 trong crop 184px), giữ kết quả model ở vùng miệng;
  WASM và dữ liệu cấp phép không đổi. Chrome kiểm mặt riêng và mẫu nữ không
  còn logo model, tiếng Việt/cắt câu dài/dừng off vẫn chạy; 12 test DH_live đạt.
  Vùng ghép phụ thuộc model hiện tại, cần kiểm lại khi nâng upstream.
  Phòng gọi tự điều khiển biểu cảm khách nam theo hội thoại, không còn nút xem thử;
  clip mới liên tục được chuẩn bị CPU, 720×404/25 FPS, không audio, khoảng
  0,890 MB cả cặp (178 keypoint/356 frame xuôi-ngược). Khi AI phản hồi,
  chọn đoạn giữ biểu cảm trong cùng video, crossfade 200 ms và giữ iframe/model/phiên backend;
  khách nữ giữ mẫu hiện tại. URL có phiên bản để không trộn code/video/keypoint
  cũ từ cache. Phòng gọi đã tự nhận biểu cảm từ LLM cùng lượt tạo lời thoại:
  tư vấn có căn cứ/phù hợp nhu cầu → interested; khó hiểu → confused;
  hứa quá mức/né câu hỏi/mâu thuẫn tài liệu → skeptical;
  xúc phạm trực tiếp hoặc cư xử thiếu chuyên nghiệp/thiếu tôn trọng → angry;
  xét ngữ cảnh kể lại/xin lỗi để về neutral. Thiếu thông tin nhưng vẫn lịch sự
  không tự động gây tức giận.
  Gửi biểu cảm trước TTS, lưu theo lượt trong settings để retry giữ kết quả;
  không thêm lời gọi model/migration. Chỉ phản ứng sau ASR/LLM, chưa trong lúc
  sale đang nói; phụ thuộc nhận dạng và LLM, có thể thấy chuyển động lặp.
  Phòng chat chưa dùng metadata biểu cảm. 54 test frontend liên quan đạt;
  typecheck và build đạt.
  Simli đã gỡ khỏi backend/frontend, API token, cấu hình mẫu/local và dependency
  LiveKit. Không sửa migration cũ đã áp; avatar mới mặc định DH_live.
  Scheduler được patch nhỏ: timer theo thời gian xử lý, không render tab ẩn;
  Chrome Windows trong QA từ ~3 FPS lên ~18 FPS ở một lần đo, nhưng lần khác
  còn ~4 FPS khi tải máy thay đổi; chưa bảo đảm 25 FPS ổn định trên laptop
  i7-8565U / UHD 620 / MX130. Chrome kiểm mẫu nam/nữ, WAV Việt, cắt câu dài,
  dừng off; phòng chat thật đã hiển thị avatar và lời mở đầu, kết thúc ra báo
  cáo. Khách nam hiện dùng người trong clip `gemini_generated_video_b403f462.mp4`
  chủ máy cung cấp (0–7,1 giây): chuẩn bị local
  bằng CPU, không train mới; video 720×404, 25 FPS, không có audio, giữ nền gốc;
  178 bộ keypoint khớp 356 frame xuôi/ngược; cặp asset 0,890 MB. Khách nữ giữ
  mẫu upstream và tách nền xanh. Chrome đã hiện mặt riêng/phát WAV Việt/dừng
  off qua harness dùng component thật. Mẫu nam cũ đã sao lưu local
  Git ignored. Hướng dẫn cặp asset và điều khoản upstream ở README frontend.
  54 test frontend liên quan, typecheck và build đạt với bản bỏ nút xem thử.
  Chrome với component/renderer thật và recorder/ASR/HTTP giả lập, dùng phản hồi LLM
  thật đã ghi: clip mới tự chuyển hoài nghi → bối rối → hứng thú → tức giận →
  bình thường theo năm lượt sale; xin lỗi được chấp nhận thì dịu lại. WAV Việt
  phát xong mỗi lượt, kết thúc cuộc gọi thành công, không lỗi console/không nút xem thử.
  Clip năm biểu cảm có mốc giữ neutral 0–15, interested 32–54, confused 72–88,
  skeptical 104–129, angry 145–172 (25 FPS), lặp xuôi/ngược tại pose biên.
  Đổi cảm xúc seek trực tiếp, giữ canvas khi seek rồi crossfade; cùng trạng thái
  không khởi động lại vòng lặp. Có thể thấy bóng chồng ngắn vì clip có chuyển động đầu.
  Cặp avatar trước nằm ở `.tmp/dh-live-multi/previous-male/` (Git ignored).
  91 test backend/API với DB, 54 test Node, Ruff, typecheck và build đạt;
  LLM thật với năm lượt tổng hợp trả đúng skeptical/confused/interested/angry/neutral.
  Diff check đạt; 7 file engine/tài nguyên còn lại khớp hash upstream.
  Chưa thử micro thật hoặc review Anti
  (bridge tự duyệt mọi lệnh chưa được chấp nhận trong phiên).
- SalesLLM đã merge qua PR #15 (`d180105`): `eval/salesllm/` có converter từ
  cây/persona, adapter LLM, runner benchmark `vi/en/zh`, dual scorer và detector
  đảo vai. Persona thêm `difficulty`/`buy_inclination`; coach thêm fallback chống
  đảo vai và kết thúc theo lời khách, giữ phát ngôn cuối và trạng thái terminal.
  Judge/mô phỏng lỗi hoặc response rỗng/bị cắt không tạo điểm thành công; adapter
  Gemini dùng token dự phòng và reasoning effort chung với scenario client.
  109 test SalesLLM/scenario đạt, Ruff sạch. Đã nghiệm thu Gemini thật: phiên text
  2 lượt (lưu/đọc lại JSON, chặn lượt sau khi kết thúc) và benchmark 1 mẫu/2 vòng
  trên cùng cây demo `20260930-133049-fbc1`. Bằng chứng ở
  `eval/results/pr15_stabilization/REPORT.md`; đây là smoke test, chưa đánh giá
  chất lượng trên tập lớn. CLI eval chưa nối API/phòng trainee hoặc điểm 4 trục.
- Bộ hội thoại bán hàng tiếng Việt 100 ca dịch từ SalesLLM-10k bằng mô hình mở
  `tencent/Hunyuan-MT-7B` (không dùng GPT) trên GPU Kaggle 2×T4:
  `eval/datasets/selling_skill_vi/selling_skill_vi_100.json`, chỉ số `qa_100.json`,
  báo cáo `REPORT.md` cùng thư mục. Công cụ `eval/translate_selling_vi.py` (chế độ `mt`:
  ghim số/tiền/đại từ/thuật ngữ theo danh mục ở câu nguồn, kiểm tra từng lượt, dịch
  lại, `mt-repair`, `package`), `eval/kaggle_job.py` và notebook `kaggle/mt_job.py`.
  75/100 bản ghi đạt toàn bộ kiểm tra tự động; 40/1.818 lượt còn lỗi được ghi trong
  `translation.errors` của từng bản ghi.
- Đánh giá AI Customer bằng LLM-as-a-Judge (theo `docs/ai_evaluation_metrics.md`): `eval/salesllm/evaluator.py`
  (`evaluate_session` → JSON report: PVR, CBA, OTA, hallucination; giám khảo chỉ gán nhãn kèm trích dẫn, mã tự tính,
  trích dẫn không khớp nguyên văn bị loại) và Auto-Runner `eval/salesllm/persona_runner.py` (phát lại lượt sale của
  100 ca, chèn 3 câu thử, ngân sách giả lập, chấm cả hội thoại gốc làm mốc). Đã chạy GPT-4.1 trên 47/100 phiên
  (dừng vì hết credit): PVR CRITICAL 0, CBA 59/59, OTA 136/136, hallucination 1/419 lượt sau khi đọc lại. Báo cáo
  `eval/results/persona_judge/gpt-4.1/REPORT.md`.

### Frontend

- Next.js 15 có trang marketing, đăng nhập (gợi ý 4 tài khoản demo: sale, trưởng nhóm, quản trị công ty,
  quản trị hệ thống) và khu vực riêng cho trainee (`/trainee`), lead (`/lead`), quản trị công ty
  (`/cong-ty`), quản trị hệ thống (`/admin`). Server action gọi backend auth; cookie phiên ký
  HMAC mang token backend; đăng xuất thu hồi token ở backend. Tài khoản demo trên trang login chỉ
  điền sẵn thông tin đăng nhập; mọi phiên vẫn cần backend auth.
- Màn quản trị công ty «Tài khoản & phân quyền» chạy trên dữ liệu thật: danh sách từ
  backend, thêm / sửa / gán vai trò / khoá / đặt lại mật khẩu qua server action.
  Layout khu vực đăng nhập hỏi lại `/auth/me` khi tải trang nên tài khoản bị
  khoá hoặc đổi vai trò bị đưa về trang đăng nhập.
- Các màn quản trị công ty «Cơ cấu đội nhóm», «Dự án», «Kho tài liệu», «Kịch bản & chân
  dung khách», «Khung đánh giá», «Cấu hình chung», «Nhật ký hệ thống» đọc/ghi
  backend thật qua server action (`app/actions/admin.ts`); phần form dùng chung ở
  `components/app/admin/form.tsx`. «Cấu hình chung» liệt kê riêng các thiết lập
  chưa có chỗ lưu (chống gian lận, chi phí) thay vì hiện giá trị giả.
  «Kho tài liệu» có nút «Tải tài liệu lên» (xem trước → sửa → lưu, cùng luồng lập
  chỉ mục nền với lead) và «Xem file gốc» qua `/api/v1/admin/documents/{preview,original}`
  trong công ty của quản trị công ty đang đăng nhập (backend suy ra từ token); proxy
  `/api/admin-documents` chỉ cho `company_admin`, giữ bearer ở server, nhận file 10 MB
  (server action giới hạn 1 MB nên không dùng).
- Các màn lead «Bảng điều khiển đội» (biểu đồ cột trục năng lực và điểm từng thành viên),
  «Hàng đợi duyệt», «Thẩm định phiên» (hội thoại kiểu Messenger: khách AI trái, sale phải,
  bong bóng sale tô màu theo điểm câu: xanh > 70, vàng 30–70, đỏ < 30), «Góp ý & chỉnh
  điểm», «Danh sách nhân sự», «Duyệt nhân sự sale», «Bản đồ năng lực», «Giao bài luyện»,
  «Kịch bản của nhóm» (`/lead/kich-ban`), «Tiến độ chứng nhận» đọc/ghi backend thật (`app/actions/lead.ts`); thao tác ghi dùng chung
  `lib/write.server.ts` với admin, đọc trang dùng `lib/page-data.server.ts`.
- Có đầy đủ route giao diện cho 32 mục điều hướng; tìm kiếm/lọc trên dữ liệu mẫu
  hoạt động ở các màn hình đã dựng.
- Phòng luyện text gọi fact-check qua Route Handler phía server; API key không đi
  xuống browser và route tự khóa trong production khi vẫn dùng auth demo.
- Phòng gọi đo micro, thời lượng nói, khoảng lặng và lượt cắt lời bằng Web Audio.
- Phòng gọi Next.js gửi audio từng lượt qua proxy nhận dạng ElevenLabs và phát
  giọng khách qua proxy TTS khi dịch vụ đã cấu hình; proxy yêu cầu phiên trainee
  và tự khóa trong production khi vẫn dùng đăng nhập demo.
- Theme sáng, tối và theo hệ thống dùng chung design token. Hệ thống token
  đã chuyển brand color chính từ xanh dương (#2563eb) sang xanh ngọc (#0d9488),
  thêm canvas background, bento card shadow và bộ component UI dùng chung
  (`bento-card`, `metric-card`, `filter-toolbar`, `locked-overlay`,
  `criterion-heatmap`, `call-interface-avatar`). Toàn bộ 50+ component marketing,
  auth, app shell, trainee, lead và admin đã cập nhật sang teal brand.
- Chuẩn hóa hệ thống Typography theo bộ kỹ năng `better-typography`: điều chỉnh thang cỡ chữ
  tăng kích thước đọc (font scale lớn hơn một chút cho tiếng Việt, tăng từ 9.5px–11.5px lên 11px–15px
  cho badge, avatar, bảng biểu, transcript chat và văn bản đọc tài liệu); áp dụng `tabular-nums`
  cho toàn bộ số điểm, timer đàm thoại và tỷ lệ phần trăm; giới hạn độ dài dòng đọc `max-w-[72ch]`
  cho nội dung tài liệu và lời thoại. Đã xây dựng và lưu kế hoạch chi tiết tại `docs/plans/2026-10-07-frontend-ui-performance-plan.md`.
- Hai phòng luyện text/gọi dùng chung `PracticePage`, catalog và API practice-chat;
  giao diện text là `PracticeRoom`, giao diện gọi là `CallRoom`. Có bộ chọn
  dự án được duyệt và persona thật từ catalog; Sale mở lời theo nút gốc, khách
  phản hồi theo persona/nhánh hợp lệ của cây và vặn lại ngay khi sale nói lệch tờ phao. Trong
  lúc luyện không hiện thẻ kiểm chứng; khẳng định về giá/chính sách/pháp lý được kiểm
  chứng có trích dẫn sau khi kết thúc. Báo cáo phiên hiện «Đang đối chiếu tài liệu và chấm
  điểm…» và tự tải lại khi `scoring_status=pending`; dòng diễn biến hiện điểm từng lượt.
  Nối start → turn → end → báo cáo phiên thật; chặn thao tác khi đang xử lý và báo
  lỗi lưu/gửi. Proxy `/api/practice-chat/*` giữ API key phía server, kiểm quyền lại
  mỗi yêu cầu và tự khóa production khi vẫn dùng auth demo, trừ khi đặt
  `DEALMIND_OPEN_ALL_FEATURES=1` (bản demo pitching trên VM, `docs/DEPLOY_GCP.md`).
- Hai phòng dùng chung `PersonaPicker` theo bố cục chọn khách của xưởng: bốn
  lựa chọn nhanh, khách ngẫu nhiên/bốc khách khác, ba ô phong cách/ý định mua/
  mối quan tâm và một hồ sơ xem trước. Chọn tổ hợp đổi đúng persona ID gửi LLM;
  tổ hợp không còn hoạt động bị khóa. Persona cũ nằm trong ô chọn riêng,
  không dựng 36 thẻ lên màn hình. Phần sân khấu gọi/thu âm/tổng kết giữ nguyên.
- Phòng gọi giữ giao diện cũ: chuẩn bị → sân khấu cuộc gọi → tổng kết, giữ nút/phím
  cách để nói, sóng micro, ghi chú và số đo thời gian nói/khoảng im lặng/cắt lời.
  Thu từng lượt tối đa 60 giây; thả nút nhận dạng bằng ElevenLabs Scribe v2
  (`src/services/stt.py`) rồi gửi vào cùng LLM khách với phòng text. Lỗi ASR giữ
  audio để thử lại, không tạo lượt giả. Màn chuẩn bị đọc `GET /api/voice/stt/status`,
  hiện tên dịch vụ và khóa bắt đầu khi chưa `san_sang`. Chỉ cần `ELEVENLABS_API_KEY`;
  poll kiểm cấu hình, không gọi mạng hoặc phát sinh chi phí STT.
  Nút bắt đầu có lý do khóa ngay bên dưới (aria-describedby). Mỗi lượt có nhãn
  ElevenLabs; lỗi mạng/hạn mức/khóa báo lỗi, không chuyển sang dịch vụ khác.
  Kết quả đo ElevenLabs đã lưu: `eval/results/stt_compare/REPORT.md`.
  API voice và coach audio không yêu cầu mốc từng từ vì chỉ dùng văn bản;
  pipeline ASR cần mốc từ vẫn giữ hành vi cũ. API voice log thời gian STT/TTS
  (không ghi nội dung/khóa), bổ sung cho timing classifier/RAG/fact-check/customer.
  Lỗi LLM giữ bản nhận dạng và gửi lại đúng số lượt, không nhận dạng lại.
  Phát lời khách bằng giọng trình duyệt có mã `vi`, hoặc proxy TTS khi thiếu giọng
  Việt; không rơi về giọng mặc định tiếng Anh. Có nghe lại/dừng giọng khách, hủy
  request và giải phóng micro/audio khi rời trang. Lời khách và dẫn chứng lấy từ
  backend, không dùng hội thoại hoặc fact-check viết sẵn. Tổng kết chỉ hiện sau
  khi lưu kết thúc thành công. Chuyển phòng giữ lựa chọn dự án/persona, khóa tab
  trong phiên đang luyện. Proxy giữ khóa ở server và khóa production demo
  (mở bằng `DEALMIND_OPEN_ALL_FEATURES=1`).
  Đã bỏ khối «Giọng và tính cách khách» cùng các preset vùng giọng/tốc độ/cắt lời;
  TTS backend chọn nam/nữ theo xưng hô persona, phát ở tốc độ bình thường.
  Lượt thu chỉ tự dừng ở 60 giây, không cắt sau 7/12 giây hoặc ghi khách chen
  ngang giả. Vẫn đếm việc sale thật sự chen vào lúc khách đang phát lời.
- `/trainee/phong-goi` có công tắc «Bật camera» và hình xem trước trong màn chuẩn bị/cuộc gọi.
  Lấy mẫu khuôn mặt bằng Web Worker local trong lúc thu audio; chỉ gửi hệ số biểu cảm.
  Proxy `/api/voice/vision` kiểm origin, vai trò và phiên backend để lưu tóm tắt,
  hiển thị «Khuôn mặt · lượt N» trong bản ghi và tổng kết; lỗi camera/vision không chặn thoại.
  Tắt camera, cúp máy hoặc rời trang giải phóng thiết bị; gọi lại bỏ kết quả phiên cũ.
  Kết quả được lưu theo lượt sale trong DB để sale/Lead xem lại; không dùng để chấm điểm.
- Camera phân tích trên trình duyệt, không phụ thuộc trạng thái dịch vụ giọng nói.
  Proxy/client nhận dạng hiển thị lý do từ chối do backend trả về (im lặng, tạp âm,
  lỗi dịch vụ) để người tập kiểm tra micro thay vì chỉ báo lỗi chung.
- Theme sáng, tối và theo hệ thống dùng chung design token.
- Trang `/scenario/` và `/live/` trên backend dùng trực tiếp API scenario/voice.
- `/lead/tai-lieu` là trang riêng (không còn gộp tab với xưởng): chọn dự án, tải file/xem trước/sửa, lưu và theo dõi
  xử lý nền, xem nội dung/thử lại lỗi; chọn tài liệu còn hiệu lực để chuyển sang xưởng.
  Xưởng `/lead/kich-ban/xuong` chọn dự án/ngày từ DB, dùng nguồn đã lưu thay vì tự nạp
  Sunrise mẫu. Xưởng không còn ô sửa tài liệu: chỉ liệt kê bộ tài liệu đang dùng và dẫn
  sang `/lead/tai-lieu` để nạp/cập nhật (trang `/scenario/` độc lập vẫn sửa được mẫu); đổi bộ tài liệu
  phải trích claim lại, không dùng claim của cây/tác vụ cũ để sinh cây mới.
- `/lead/kich-ban/xuong` tích hợp nguyên xưởng backend bằng iframe cùng origin qua
  `/api/scenario-studio/[[...path]]`: trích claim, sinh cây, cổng đo, duyệt phiên bản,
  kho dữ liệu. Đã bỏ toàn bộ phần luyện tập khỏi xưởng lead (tab, chat, gọi,
  nút luyện tại nút cây và endpoint coach/voice ở proxy); bộ chọn 36 tổ hợp và
  luyện tập nằm ở hai phòng sale. Proxy kiểm phiên backend ở mỗi
  request, chỉ cho lead, kiểm origin khi ghi; tên duyệt lấy từ tài khoản thật.
  Dữ liệu cây/duyệt lưu trên đĩa ở `data/scenario/`, theme dùng token chung.
  Claim, nhật ký và cổng đo gom trong một mục xổ xuống mặc định đóng; nút sinh
  cây/loading luôn hiện. `POST /api/scenario/build/jobs` trả 202, tạo cây nền từ
  snapshot; trang poll trạng thái, chặn bấm trùng và tiếp tục theo dõi khi quay lại.
  Cây/báo cáo lưu trước khi báo hoàn tất. Tác vụ chỉ sống trong một tiến trình dev;
  restart backend mất trạng thái tác vụ, cây/báo cáo đã lưu vẫn giữ trên đĩa.
- Footer khu vực đã đăng nhập tự gọi `/api/ping` (Route Handler phía server →
  backend `/api/v1/ping`) và hiện đã kết nối / không kết nối được backend.
- Khu trainee dùng sidebar 240px kiểu SaaS, `/trainee` chuyển tới kho tình huống;
  picker theo bố cục ba vùng có persona portrait, configurator trắng cuộn riêng,
  lọc dự án/cảm xúc và CTA dính đáy. Phòng gọi dùng sân khấu sáng, avatar glow theo
  trạng thái và nút mic/kết thúc tròn; audio handlers giữ nguyên.
- `/trainee-preview` là preview UI chỉ trong development khi bật
  `DEALMIND_DEV_PREVIEW=1`; không tạo session. Route trainee thật vẫn cần auth và
  preview bị ẩn trong production.

### Kiểm thử hiện có

- Test luồng LangGraph mẫu, health/status API, validation API key và request
  fact-check.
- Test parser Markdown, ràng buộc tenant/ngày hiệu lực, citation và payload gửi
  Gemini.
- MediaPipe browser: test vòng đời worker ở frontend, kiểm schema/tổng hợp backend
  `tests/test_services/test_vision_processor.py`, quyền/lưu/đọc báo cáo và Chromium model thật.
- Scale test dựng cây kịch bản `eval/scale/` (bộ tài liệu 1K–50K từ, runner ghi CSV
  theo từng ca, 3 biểu đồ + bảng tổng hợp); test offline `tests/test_eval_scale.py`.

## Đang mô phỏng hoặc giới hạn

- Loại sản phẩm theo dự án chỉ có 3 bộ từ khóa (bất động sản, xe, sản phẩm khác), viết tay và kiểm trên tài liệu
  mẫu bất động sản và vài đoạn mẫu về xe, chưa kiểm trên tài liệu xe thật. Chỉ tác tử phân loại/độ phủ tài liệu
  đi theo loại sản phẩm. Xưởng sinh cây, khách AI và tờ phao vẫn viết cho bất động sản.
  Quản trị công ty chưa có ô chọn loại sản phẩm (chỉ lead chọn).
- Mỗi lần xem trước, soát tài liệu, xem danh sách dự án của quản trị hoặc danh sách tài liệu của sale, hệ thống
  đọc lại 3 đoạn đầu mỗi tài liệu để tự nhận loại sản phẩm. Kết quả không được lưu.

- Giọng ElevenLabs theo tính cách:
  - Mới dùng giọng có sẵn (giọng tiếng Anh đa ngữ đọc tiếng Việt). Gói ElevenLabs hiện tại là Free nên API chặn
    giọng tiếng Việt trong Voice Library (lỗi 402 «paid_plan_required»). Khoá cũng thiếu quyền `voices_read`.
    Cấu hình `ELEVENLABS_PERSONA_VOICES` đã sẵn để gắn giọng tiếng Việt khi nâng gói.
  - Chưa nghe kiểm phát âm và độ khác giữa tính cách, cảm xúc; mới đo thời lượng và cao độ trên 8 mẫu, mỗi mẫu 1 lần.
    «Hứng thú» gần như không khác «bình thường» về thời lượng. Cảm xúc chỉ đổi được tốc độ/độ ổn định trên
    cùng một giọng (Flash v2.5), chưa phải diễn cảm xúc thật. Thông số `PERSONA_TONES`/`EXPRESSION_SHIFT` là giá trị
    khởi điểm.
  - Ngưỡng chặn đọc lan man suy từ ít mẫu (đọc đúng chậm nhất ~15 ký tự/giây). Lần đọc lại làm câu đó chậm gấp đôi.
  - Nhận tính cách bằng từ khóa trên chữ tự do của chân dung.
  - Chưa stream audio (vẫn đợi đủ câu), chưa đo lại độ trễ so với OpenAI `tts-1`.
- Tờ phao trước cuộc gọi: nhánh LLM viết lời mới kiểm bằng LLM giả; lần gọi thật
  2026-10-15 bị OpenAI từ chối khóa (401) nên chỉ xác minh bản dự phòng do code dựng.
  Persona tạo tay được đoán mối quan tâm/phong cách bằng từ khóa. Cache mất khi khởi
  động lại, không chia sẻ giữa worker. Chưa gắn vào phòng chat (chỉ phòng gọi).
- Camera phân tích trên server: đã chạy model thật trên ảnh mẫu (local Windows và container
  `python:3.11-slim`, ~28 ms/khung) và 1 lời gọi Agent thật (528/190 token gpt-4.1-mini). Chưa thử camera thật
  trong trình duyệt, chưa build lại image đầy đủ/đo tải trên VM e2-medium. Ảnh của lượt tới sau khi hậu kiểm
  đã chạy xong sẽ không được phân tích, chỉ bị dọn sau 1 ngày. Không ghi video; không vào điểm chấm.
- Scale test cây kịch bản mới đo thật 1K–10K từ, 1 lần/bậc; từ 5K trở lên là dữ liệu
  tổng hợp (biến thể phân khu của tài liệu mẫu). Bậc 20K–50K và `--repeats 3` chưa chạy.
- Hai phòng trainee đã cho chọn 36 tổ hợp và đưa hồ sơ vào customer LLM có
  evidence; chưa chạy nhánh cây/định tuyến của Persona Engine trong xưởng lead.
  Tính cách hiện được LLM diễn theo prompt, chưa áp luật code về hỏi lại, khóa
  chủ đề hay chốt. Chưa tự nhận biết kết thúc tự nhiên hay streaming.
- LangGraph `/chat` vẫn là agent mẫu, chưa phải luồng huấn luyện DealMind hoàn chỉnh.
- Điểm kép SalesLLM eval chưa nối DB/rubric 4 trục; chưa có checkpoint BERT được
  nghiệm thu nên bài smoke dùng LLM intent judge. Kết thúc tự nhiên và chống đảo
  vai trong coach còn dùng regex, chưa kiểm độ chính xác trên tập lớn.
- Đánh giá AI Customer mới có 47/100 phiên (42 hàng hóa, 5 tiền gửi; chưa có bảo hiểm/đầu tư), giám khảo cùng mô
  hình GPT-4.1 và chưa đo độ nhạy (`judge-check` chưa chạy); 2/3 cờ vi phạm của giám khảo là báo nhầm. Chưa tính
  PC/GDP/ACS, chưa chạy trên phiên thật của phòng luyện (prompt khách DealMind chỉ cho bất động sản).
- Bộ SalesLLM tiếng Việt 100 ca mới qua kiểm tra tự động và đọc kiểm một phần, chưa
  có người song ngữ duyệt. Thuật ngữ bảo hiểm/ngân hàng chưa đồng nhất giữa các lượt.
  Chưa có bộ phân loại ý định tiếng Việt nên chưa tính điểm kép trên bộ này.
- Hai phòng đã ghi `practice_sessions`, `session_turns`, `fact_checks` thật và chấm
  4 trục khi kết thúc; OpenAI đã kiểm thử bằng hội thoại/tài liệu giả, chưa nghiệm thu
  chấm lại phiên người dùng thật. Báo cáo demo vẫn có điểm từ seed (`backend.db.demo_practice`).
  DB dev bổ sung 3 persona mẫu có sẵn và 1 kịch bản duyệt mẫu cho An Phúc, không
  thay cấu hình dự án hay thêm điểm giả. Còn dùng `src/frontend/lib/demo/` cho kiểu/chế
  độ trợ giúp hai phòng. «Điểm nghẽn của đội» đã được gỡ theo yêu cầu. Lộ trình 5 chặng
  cũng đến từ seed (`seed_training`); chưa có màn quản trị để sửa chặng/bài học.
- Bộ phân loại lời sale đã nghiệm thu 12 câu giả lập bằng Gemini thật và một phiên
  HTTP đầy đủ; chưa đo độ chính xác trên tập hội thoại lớn. Fact-check vẫn nhận
  nguyên câu sale, chưa tách nhiều khẳng định hay viết lại câu trả lời rút gọn thành
  khẳng định đầy đủ theo ngữ cảnh.
- Warmup/keep-alive chỉ giảm phần nạp embedding (đã đo cold 9,43 giây), không loại
  thời gian tính embedding hoặc chờ Gemini. Model có thể bị gỡ khi thiếu bộ nhớ
  hoặc sau 30 phút không dùng; warmup thất bại thì lượt fact-check vẫn phải nạp model.
  Mẫu query ngắn warm RAG 0,15 giây không đại diện mọi câu: câu demo tiếng Việt đầy
  đủ đo embedding 5,58 giây trong lượt đầu, truy xuất lặp cùng câu mất 0,94 giây.
- Điểm tạm quá hạn duyệt chưa tự chốt (cần job định kỳ).
- Ngoài proxy xưởng kịch bản, kiểm phiên với backend chỉ chạy khi tải trang
  (layout), không chạy ở mỗi lần chuyển trang phía client. Đã có giới hạn đăng nhập sai,
  tự đổi mật khẩu/thu hồi phiên; chưa có quên mật khẩu qua email hoặc refresh token.
  Gợi ý demo chỉ hiện ở dev; production từ chối mật khẩu demo chưa đổi.
- Admin: «Bảng điều khiển» và «Chất lượng chấm điểm» vẫn là số liệu mẫu (cần dữ
  liệu phiên luyện/điểm chưa có). Tài liệu mẫu nạp bằng CLI `rag_cli ingest`:
  xoá mà file nguồn còn thì lần ingest sau nạp lại.
  Rubric đã được ghim khi mở phiên và dùng trong pipeline chấm; cấu hình nháp
  chỉ có hiệu lực cho phiên mới sau khi quản trị bấm Áp dụng.
- Các thao tác ghi đã nêu ở admin/lead/trainee và xưởng kịch bản đã có backend;
  các thao tác còn mô phỏng khác báo rõ chưa nối backend.
- Phòng gọi Next.js lưu ghi âm từng lượt sale vào MinIO sau khi lượt được ghi
  (`POST /api/v1/trainee/practice-chat/{id}/turns/{n}/audio`, `session_turns.audio_path`,
  kiểm định dạng WebM/Ogg/MP4/MP3/WAV và chữ ký file, tối đa `MAX_AUDIO_MB`); lưu lỗi
  chỉ ghi chú dưới lượt, không dừng cuộc gọi. Lead nghe lại ở «Thẩm định phiên» qua
  `/api/session-audio/{phiên}/{lượt}` (chỉ phiên trong nhóm). Báo cáo của sale chưa có
  trình phát; đã có chính sách giữ/xóa ghi âm theo công ty và lịch maintenance trong
  compose, chưa triển khai lịch lên VM. Nhận dạng cần ElevenLabs (khóa có quyền
  Speech to Text, tính tiền theo giờ audio).
  Khi dịch vụ lỗi hoặc chưa cấu hình, giao diện báo không có bản chép lời thay vì
  hiển thị câu mô phỏng. Pipeline lượt nói riêng vẫn dùng ASR mock mặc định.
  Khách chưa chủ động ngắt thu âm theo persona. Giọng trình duyệt chỉ lọc tiếng
  Việt, chưa bảo đảm đúng vùng/giới tính; TTS backend chọn nam/nữ theo xưng hô.
- Nạp tài liệu dùng một worker trong một tiến trình; chưa có OCR cho PDF scan hay
  hàng đợi bền cho nhiều tiến trình. Tài liệu mẫu nạp bằng CLI `rag_cli ingest` vẫn
  đọc từ `mock-documents/` trong repo, không qua MinIO. Cần đặt ngày hiệu lực tránh
  chính sách chồng phiên bản.
- Xưởng kịch bản có namespace riêng và kiểm quyền cho nguồn DB; kho demo legacy
  vẫn dùng chung, proxy Next.js vẫn bị khoá trong production (trừ bản demo đặt
  `DEALMIND_OPEN_ALL_FEATURES=1`). Dữ liệu seed vẫn là
  giả lập; cây lấy nguồn DB đã duyệt được công bố vào bảng scenarios/scenario_versions. Chưa kiểm tra giao diện/micro thật trên
  trình duyệt vì công cụ không có phiên trình duyệt kết nối.
- Fact-check hiện nhận một claim mỗi request và frontend đang cố định project mẫu
  `AN_PHUC_RIVERSIDE`.

## Chưa triển khai

### Để sau: cần tích hợp AI hoặc lưu trữ ngoài (chủ dự án tự làm)

- Luật chủ động ngắt lời/đổi chủ đề của Persona Engine chưa được nối vào phòng
  practice-chat. Phòng luyện đã dùng persona DB và đi theo cây ghim; xưởng đã công bố
  cây được duyệt vào DB. Điểm từng lượt Sale do bộ chấm nền ghi khi thành công.
- Kho tài liệu: OCR PDF scan.
- Nhắc bài/thông báo qua kênh ngoài (email/push); hiện «Nhắc» lưu góp ý và gửi thông báo cá nhân trong ứng dụng.

### Khác

- Bộ đánh giá độc lập cho «Chất lượng chấm điểm» (kappa/độ chính xác trích dẫn);
  thống kê phiên, điểm, lần duyệt và sai lệch máy–người đã đọc dữ liệu thật.
- Nghiệm thu triển khai production, reverse proxy rate limit và vận hành bảo mật trên máy chủ thật.
- Streaming hội thoại; đồng ý audio/hình ảnh đã được lưu theo phiên và retention/xóa có lịch compose.
- Triển khai production, quan sát hệ thống và kiểm thử tải/SLA. Bản demo đã deploy tay lên một VM
  GCP (`deploy/vm/`, `docs/DEPLOY_GCP.md`), có trang xem log Dozzle; workflow
  `.github/workflows/deploy-vm.yml`: CI chạy thật trên runner tự host `team-48`; job deploy trước đây
  bị skip (thiếu Repository variables) rồi bị chặn vì billing runner GitHub-hosted, nay chuyển sang
  `team-48`. Kiểm ngày 14/10: VM chạy `97ba247` sau workflow thành công; workflow
  main `20da86a` tiếp theo bị chặn ở test cache-write, chưa deploy các sửa 14/10.

## Việc tiếp theo hợp lý

1. Giữ nguyên tài khoản và Stripe production theo xác nhận ngày 14/10; đợt hiện
   tại chỉ hoàn thiện local. Kế hoạch triển khai/backup/bảo trì xét riêng khi có yêu cầu release.
2. Nghiệm thu chất lượng hội thoại/persona và chống suy diễn trên tập ca lớn hơn.
3. Đo lại độ trễ một lượt trên model thật sau khi tách hai tiến trình (tờ phao làm prompt dài thêm ~2.500–3.000 token); chuyển hàng hậu kiểm sang bảng jobs trước khi chạy nhiều bản API.
4. Nghiệm thu micro/ASR/TTS trên trình duyệt thật và nối luật hành vi khách.

## Thay đổi gần đây

| Ngày | Thay đổi | Kiểm tra |
| --- | --- | --- |
| 2026-10-18 | Dải «Một quy trình xoay quanh» trên trang chủ trượt liên tục: trước đứng yên vì `motion-safe:animate-logo-scroll` không sinh CSS (class tự viết, không phải utility Tailwind v4). Nay dùng class thường, 4 bản sao trượt -50% để không hở mép, dừng khi hover, mờ hai mép, tắt khi `prefers-reduced-motion`. | Chrome thật 390/1280/1920px: dịch ~49px/s, nửa dải 1.947px > màn hình, dừng khi hover; reduced-motion đứng yên. Frontend 250/250, typecheck, `next build` sạch. |
| 2026-10-18 | Gỡ script thu trace dùng một lần theo yêu cầu; bỏ liên kết/lệnh chạy, ghi rõ trạng thái trong manifest. | Kiểm tra tham chiếu, JSON/link/diff-check và hash 5 export giữ nguyên; không gọi API mới hoặc chạy lại toàn bộ test ứng dụng. |
| 2026-10-18 | Gộp 5 receipt trace vào manifest, xóa phần input/output trùng với export; sửa runner và liên kết tài liệu. | Đối chiếu đủ trường receipt, input/output và hash 5 export giữ nguyên; giữ ca 05 sai nhãn. Kiểm tra offline, Ruff và link/diff-check; không gọi lại API có phí. |
| 2026-10-18 | Bổ sung ảnh trace thật không có con trỏ, 5 trace mẫu có input/retrieval/LLM/output và runner tái hiện; cập nhật AI Logs/hồ sơ/evaluation. | Đọc lại 20 observation từ Langfuse, kiểm cây/citation/JSON/hash; 4/5 ca khớp ground truth, giữ lỗi NOT_FOUND/UNVERIFIABLE. Accounting 0,00408402 USD; Ruff/syntax/link/diff-check đạt. Không deploy hoặc đổi tracing mặc định. |
| 2026-10-18 | Dọn 35 file không dùng (~28,2 MiB), lưu trữ 5 tài liệu/template và sửa tham chiếu; đồng bộ tài liệu camera với hậu kiểm server. | 250 frontend + 50 backend đạt; Ruff/typecheck/build 57 trang/diff-check đạt; đối chiếu hash code/cấu hình/test/model đang dùng. Không có link hỏng mới trong 161 đích; 5 link cũ còn nguyên. Chưa kiểm thiết bị thật hoặc deploy. |
| 2026-10-18 | Hoàn thiện hồ sơ nộp: README/checklist, journal hồi cứu, worklog 396 commit, AI Logs và báo cáo evaluation đúng phạm vi; bỏ link ảnh smoke không có file. | 235 link nội bộ/JSON/số liệu trace/diff-check đạt; 20 backend auth/tracing và 6 frontend tracing đạt. Website/ping/ready 200, revision f3674c1; xuất 3 observation/1 trace DEMO từ Langfuse. Không deploy, không gọi AI mới; slide/video cuối đang làm. |
| 2026-10-18 | Code dựng cấu trúc cây từ claim hợp lệ; AI chỉ viết hội thoại theo lô có schema, thử lại phần sai và dùng mẫu chuẩn khi API lỗi. Lưu phạm vi intent, giữ 19 chỉ số, tự mở kết quả mới trong Xưởng; cập nhật runner scale theo contract mới. | OpenAI thật: 3 claim 4,812s, 18 claim 3,922s, cả hai 0 lỗi chặn/không dùng mẫu dự phòng. Toàn bộ backend 1.027 passed (2 warning thư viện VAD), bổ sung 50 test builder/client/scale; 19 frontend, typecheck/Ruff/diff-check đạt. API lưu/đánh giá lại và runtime trainee tới nút kết đã đạt. Chưa deploy; receipt scenario_builder_20261018.json. |
| 2026-10-17 | Thêm spinner và làm mờ/khóa cây trong lúc sinh; kiểm tra tài liệu DEMO và tác vụ AUTOMP trên production bằng thao tác chỉ đọc. | Typecheck, 18 test Xưởng và Chrome local đạt loading/mở khóa sau lỗi; fixture local đã xóa, không gọi AI. 2 tài liệu nguồn và 18 claim của tác vụ khớp; lỗi là timeout OpenAI lúc sửa cây. Ghi nhận riêng scan The Mira lỗi OCR và 2 CV cùng tên; không đổi production. |
| 2026-10-17 | Resolve conflict STATUS khi gộp dev vào nhánh Xưởng: giữ cả nội dung Xưởng và rubric, khôi phục đúng tiêu đề, phân biệt lỗi catalog trước merge với trạng thái schema hiện tại. | 48/48 test frontend Xưởng/rubric/hướng dẫn, 36/36 backend rubric động/trainee, typecheck và diff-check đạt. Chưa build hoặc nghiệm thu lại xưởng → trainee bằng trình duyệt/AI thật. |
| 2026-10-17 | Kiểm thử xưởng → trainee, không sửa code: công bố cây nháp và mở chat/voice bằng DB thật trong transaction rollback; phát hiện catalog 500 do schema rubric cố định 4 trục không khớp 6 tiêu chí trong DB. Tone node được gửi làm ngữ cảnh chấm, không điều khiển TTS khách hay hiển thị trong hint. | Công bố/mở hai kênh đúng 22 nút/39 nhánh đạt; HTTP catalog lỗi 500 tái hiện hai lần. Đã xác minh bản live cũ giữ nguyên, 0 bản/phiên thử còn lại. Chưa chạy hội thoại AI/STT/TTS/chấm điểm mới xuyên suốt; receipt `scenario_trainee_e2e_20261017.json`. |
