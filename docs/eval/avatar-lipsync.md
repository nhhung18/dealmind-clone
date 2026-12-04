# Khớp khẩu hình avatar khách AI (DH_live) — trước/sau

Đo ngày **04/11/2026**. Phạm vi: phòng gọi video dùng renderer DH_live trong
[public/dh-live/](../../src/frontend/public/dh-live/). Không đổi model WASM, video hay dữ liệu avatar.

## Kết luận

- **Nguyên nhân lệch tiếng–miệng:** `DHLiveMini.wasm` tiêu thụ đúng **một khung âm 40 ms mỗi lần gọi**
  `_updateBlendShape`, không đọc đồng hồ. Renderer gọi một lần mỗi khung vẽ, nên khi vẽ dưới 25 FPS miệng chạy
  chậm hơn tiếng và trôi dần: độ trễ ≈ `t × (1 − FPS/25)`. Hết câu thì audio dừng và phần khẩu hình còn lại bị bỏ.
  NOTICE của renderer đã ghi máy Windows của nhóm vẽ khoảng 18 FPS, có lần chậm hơn.
- **Bản sửa khóa miệng theo đồng hồ âm thanh:** mỗi khung vẽ gọi WASM đủ số lần để bắt kịp vị trí tiếng đang phát
  ra loa, giữ nguyên nếu đang đi trước. Ở 25 FPS kết quả giống hệt bản cũ; dưới 25 FPS miệng không còn trễ.
- **Ổn định:** tắt camera giữa cuộc gọi (gỡ iframe avatar) trước đây làm lượt nói của khách **treo 45 s** rồi mới
  phát bằng audio thường; nay chuyển ngay sang audio thường. Khi Sale chọn "Gọi video", tài nguyên avatar được tải
  sẵn trong lúc kiểm tra thiết bị, không chờ, không làm chậm việc mở phòng.

## Cách đo và kết quả

**Thí nghiệm WASM** ([simulate_lipsync.cjs](../../eval/avatar_lipsync/simulate_lipsync.cjs)): chạy
`DHLiveMini.wasm` thật trong Node, mỗi lần một instance mới. Đổi đồng hồ giữa các lần gọi từ 0 đến 200 ms cho kết
quả giống hệt (sai khác tối đa 0,0), xác nhận WASM đếm theo số lần gọi. Mỗi lần gọi tốn ~0,14 ms.
Bản "sau" dùng nguyên văn `updateMouth()` từ MiniLive2.js. Dữ liệu là 12 clip TTS tiếng Việt (84 s) trong
`eval/results/stt_compare/audio/*_tts.mp3`, chuyển sang WAV 16 kHz.
Số thô ở [simulation_20261104.json](../../eval/results/avatar_lipsync/simulation_20261104.json).

| FPS vẽ | Tương quan miệng–độ to tiếng (trước → sau) | Miệng chậm trung bình | Chậm nhất cuối câu | Khẩu hình được hiện |
|---|---|---|---|---|
| 25 | 0,42 → 0,42 | ~0 → ~0 | ~0 → ~0 | 100% → 100% |
| 20 | 0,09 → 0,44 | 0,77 s → ~0 | 2,49 s → 0,01 s | 80% → 100% |
| 18 | 0,15 → 0,44 | 1,08 s → ~0 | 3,50 s → 0,02 s | 72% → 100% |
| 15 | 0,05 → 0,43 | 1,55 s → ~0 | 4,99 s → 0,01 s | 60% → 100% |
| 12 | 0,03 → 0,44 | 2,02 s → ~0 | 6,52 s → 0,02 s | 49% → 100% |

Tương quan là Pearson giữa hệ số miệng đang hiện (kênh bám tiếng nhất ở 25 FPS) và RMS 40 ms của tiếng tại cùng
thời điểm; dùng để so trước/sau, không phải thước đo chất lượng tuyệt đối. "~0" là trong ±20 ms (nửa khung âm).

**Video so sánh trên trình duyệt** ([compare.html](../../eval/avatar_lipsync/compare.html),
[record_compare.py](../../eval/avatar_lipsync/record_compare.py)): hai renderer thật chạy cạnh nhau trong Firefox
headless (Linux), nhận cùng WAV như phòng gọi gửi; trái là revision `0624e96`, phải là bản sửa. Số đo in trên video.

| Video | FPS mỗi bên | Câu 6,0 s: trễ cuối câu (trước / sau) | Câu 12,6 s: trễ cuối câu (trước / sau) |
|---|---|---|---|
| [compare_default.webm](../../eval/results/avatar_lipsync/compare_default.webm) — không tải thêm | 20–21 | 0,79 s / 0 s | 1,69 s / 0 s |
| [compare_slow.webm](../../eval/results/avatar_lipsync/compare_slow.webm) — chiếm CPU 30 ms mỗi 40 ms | 15–18 | 1,97 s / 0 s | 3,95 s / 0,01 s |

## Thay đổi

| File | Thay đổi |
|---|---|
| [MiniLive2.js](../../src/frontend/public/dh-live/js/MiniLive2.js) | `updateMouth()`: bắt kịp `floor(vị trí × 25) + 1` khung âm, tối đa 50 lần gọi (~7 ms) mỗi khung vẽ; không có tiếng thì gọi một lần mỗi khung như cũ |
| [bridge.js](../../src/frontend/public/dh-live/bridge.js) | Phát audio tại `currentTime`, cấp đồng hồ "tiếng đang ra loa" từ `getOutputTimestamp()`; trình duyệt không hỗ trợ thì dùng `currentTime − outputLatency` |
| [index.html](../../src/frontend/public/dh-live/index.html) | Đổi phiên bản cache của hai script thành `audio-clock-1` |
| [dh-live.ts](../../src/frontend/lib/dh-live.ts) | Renderer bị gỡ khi đang sẵn sàng thì báo lỗi ngay để phát audio thường; `prefetch()` tải WASM, glue, video và landmark đúng URL renderer dùng |
| [CallRoom.tsx](../../src/frontend/components/app/trainee/CallRoom.tsx) | "Gọi video" gọi `avatar.prefetch()`; "Gọi thường" không tải |

Test: [dh-live.test.mjs](../../src/frontend/tests/dh-live.test.mjs) thêm 4 ca (bước miệng theo đồng hồ, đồng hồ của
bridge, gỡ iframe giữa cuộc gọi, prefetch đúng URL), cả 4 lỗi trên code cũ và đạt trên bản sửa.
[call-room.test.mjs](../../src/frontend/tests/call-room.test.mjs) kiểm gọi video có tải sẵn, gọi thường không tải.

## Thời gian mở phòng và dự phòng

- Mở phòng không chờ avatar: API start luôn trả `customer=None` (Sale mở lời), `avatar.start()` chạy nền. Prefetch
  không được chờ ở đâu; lỗi prefetch chỉ làm renderer tự tải lại sau.
- Avatar chưa sẵn sàng, lỗi tải (quá 30 s), lỗi WASM/audio hoặc bị gỡ: lời khách phát bằng audio thường
  (hoặc giọng trình duyệt khi TTS lỗi), transcript chữ vẫn hiện. Bản sửa không đổi các nhánh này, chỉ bỏ 45 s treo.

## Giới hạn

- Chỉ đo bằng WASM trong Node và Firefox headless trên Linux. **Chưa đo** trên Chrome/Edge Windows, Safari,
  điện thoại hay tai nghe Bluetooth (độ trễ đầu ra lớn); Safari chưa xác minh có `getOutputTimestamp`.
- Chất lượng hình miệng (model 184 px của upstream) không đổi; đôi khi thấy vệt nhỏ ở cằm khi miệng mở, có ở cả hai bản.
- Chưa đo prefetch trên mạng bị bóp băng thông; chưa xác minh Chrome dùng lại cache cho request video dạng Range.
  Gói tải nén gzip ~3,3 MB (nam) / ~3,9 MB (nữ); mạng rất chậm vẫn có thể quá 30 s và dùng giọng dự phòng.

## Chạy lại

```bash
# WAV 16 kHz mono (ffmpeg có trong imageio-ffmpeg của backend)
for f in eval/results/stt_compare/audio/*_tts.mp3; do ffmpeg -i "$f" -ar 16000 -ac 1 "/tmp/wav/$(basename "$f" .mp3).wav"; done
node eval/avatar_lipsync/simulate_lipsync.cjs /tmp/wav eval/results/avatar_lipsync/simulation.json
python eval/avatar_lipsync/record_compare.py --before-rev 0624e96 --name compare_slow --load-ms 30 /tmp/wav/s05_tts.wav /tmp/wav/s09_tts.wav
# Không có geckodriver: thêm --serve, mở URL in ra và bấm "Ghi so sánh"
```
