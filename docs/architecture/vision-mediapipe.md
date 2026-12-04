# Phân tích khuôn mặt bằng MediaPipe trên máy chủ

Phòng gọi Next.js chỉ chụp khung JPEG nhỏ khi Sale nói. MediaPipe Face Landmarker
chạy trên CPU server sau cuộc gọi; frontend không chạy model hoặc Web Worker.
Kết quả mô tả cử động khuôn mặt và tư thế đầu, không tính vào điểm kỹ năng.

## Luồng dữ liệu

Camera sau đồng ý hình ảnh → JPEG thu nhỏ → API đã xác thực → object storage tạm
→ hậu kiểm sau cuộc gọi → Face Landmarker trên CPU → chỉ số và ghi chú → dọn ảnh.

- [browser-vision.ts](../src/frontend/lib/browser-vision.ts) chụp khoảng 2 khung/giây,
  cạnh dài tối đa 320 px, chất lượng JPEG 0,7. Mỗi lượt giữ tối đa 60 khung và
  120 giây; lượt dài được giãn nhịp lấy mẫu để giữ giới hạn.
- [practice-voice.ts](../src/frontend/lib/practice-voice.ts) gửi khung hình qua proxy
  frontend tới `POST /api/voice/vision` sau khi đã có lượt Sale được lưu.
- [voice.py](../src/api/voice.py) kiểm metadata, mốc thời gian và từng ảnh JPEG tối đa
  80.000 byte. Quyền gọi tiếp tục phụ thuộc đăng nhập, tenant/chủ phiên, lượt Sale
  và đồng ý xử lý hình ảnh; không tin chỉ số biểu cảm do client tự khai.
- [media.py](../src/backend/services/media.py) đóng gói JPEG và metadata vào object
  storage theo tenant/phiên/lượt, lưu trạng thái `queued`. Kho chưa sẵn sàng trả lỗi.
- [vision_review.py](../src/backend/services/vision_review.py) chạy sau chấm điểm,
  dùng [vision_processor.py](../src/services/vision_processor.py) để phân tích bằng
  Face Landmarker chế độ VIDEO. Mỗi lúc chỉ một phiên trong tiến trình hậu kiểm.
  Kết quả từng lượt vào `SessionTurn.vision`; ghi chú phiên ở
  `practice_sessions.settings["vision_review"]`.

Hậu kiểm cố gắng xóa object ảnh sau mỗi lượt, kể cả lượt phân tích lỗi. Ảnh sót
được dọn theo TTL một ngày khi tác vụ dọn chạy; không phải cam kết xóa đúng sau
24 giờ nếu tiến trình hậu kiểm không hoạt động. Lỗi camera không được làm hỏng
điểm hoặc hội thoại đã lưu.

## Đóng gói và cấu hình

- Backend cài MediaPipe Python từ `requirements.txt`; model mặc định ở
  [models/face_landmarker.task](../models/face_landmarker.task), cấu hình qua
  `VISION_MODEL_PATH`. Giữ [thông tin nguồn model](../models/MEDIAPIPE_NOTICE.txt).
- Backend cần object storage và tiến trình hậu kiểm hoạt động. Phân tích CPU
  không cần Kaggle hoặc GPU; camera trình duyệt cần HTTPS hoặc localhost.
- Bộ JS/WASM trong `src/frontend/public/mediapipe/` đã gỡ vì không còn nơi gọi.
  `npm run dev`/`build` không có bước sao chép MediaPipe từ npm.
- Trang legacy `/live/` vẫn có module camera riêng ở
  [web/live/vision.js](../web/live/vision.js), dùng tài nguyên CDN riêng. Việc gỡ
  bundle local của Next.js không thay đổi trang này.

## Kết quả và giới hạn

Kết quả server có `source=mediapipe`, `provider=server_cpu`,
`measurement_origin=server`; lớp lưu kết quả giữ `affects_score=false`.
Các chỉ số gồm tỷ lệ thấy mặt, cười, hạ chân mày, nhìn ra ngoài khung,
trung bình blendshape và các đoạn cử động đáng chú ý có mốc thời gian.
Không có dữ liệu hoặc model lỗi phải hiện trạng thái bỏ qua/lỗi, không tạo kết quả giả.

Blendshape không phải xác suất cảm xúc hoặc mức tự tin. Các trường tương thích
`valence_mean`, `arousal_mean`, `dominant_emotion` giữ null;
`au_means` và `emotion_distribution` giữ rỗng. Ghi chú hậu kiểm chỉ mô tả quan sát
và gợi ý luyện tập, không xác minh danh tính hoặc kết luận trạng thái tâm lý.

Nghiên cứu đưa thể hiện qua camera vào chấm điểm (so sánh hướng tiếp cận, tiêu chí, trọng số, rủi ro) và
prototype chỉ chạy ngoài production ở [expression-scoring.md](../eval/expression-scoring.md).

Kiểm tra liên quan: [browser-vision.test.mjs](../src/frontend/tests/browser-vision.test.mjs),
[test_vision_processor.py](../tests/test_services/test_vision_processor.py) và
[test_vision_persistence.py](../tests/test_api/test_vision_persistence.py).
Báo cáo [smoke trình duyệt ngày 14/10](../eval/results/mediapipe_browser_smoke_20261014.json)
được giữ làm bằng chứng lịch sử của phiên bản cũ, không mô tả kiến trúc hiện tại.
Kết quả kiểm chứng và giới hạn nghiệm thu tại [STATUS.md](../STATUS.md).
