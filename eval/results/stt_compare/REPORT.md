# Đánh giá Speech-to-Text ElevenLabs Scribe v2

Dữ liệu ElevenLabs đã đo trong đợt đánh giá 2026-10-07 được giữ nguyên trong
`raw.jsonl`. Các bảng được tính lại trong [measurements.md](measurements.md)
và `summary.json`; đây không phải lần đo dịch vụ mới.

Bộ thử gồm 12 câu sale bất động sản với ba biến thể sạch, ồn và điện thoại,
lặp ba lần; thêm đoạn im lặng, tiếng ồn và thử gửi bốn yêu cầu song song.
Audio tổng hợp bằng Edge TTS, chưa thay thế nghiệm thu micro/người nói thật.
WER/CER chuẩn hóa dấu câu và cách viết số trước khi so với lời chuẩn trong corpus.

Tái tính offline: `python eval/stt_compare.py report`.
Chạy phép đo có phí: `python eval/stt_compare.py run --repeats 3`.
Giá 0,22 USD/giờ trong script là giả định lịch sử của phép đo, cần kiểm tra lại khi lập ngân sách.

Phòng gọi hiện dùng duy nhất ElevenLabs. Cấu hình `ELEVENLABS_API_KEY` ở backend,
bật quyền Speech to Text; `ELEVENLABS_STT_MODEL` mặc định `scribe_v2`.
Thiếu khóa, lỗi dịch vụ hoặc không có lời nói đều báo lỗi; không tạo lời thoại giả.
