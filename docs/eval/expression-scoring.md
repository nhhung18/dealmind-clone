# Nghiên cứu: đưa biểu cảm khuôn mặt của Sale vào chấm điểm

Ngày **04/11/2026**. Đây là nghiên cứu và prototype; production **giữ nguyên `affects_score=false`**.
Hiện trạng camera ở [vision-mediapipe.md](../architecture/vision-mediapipe.md).

## Tóm tắt đề xuất

- Chọn **hướng 1: blendshape + hướng đầu của MediaPipe kèm luật**, chấm **hành vi quan sát được** so với đường nền
  của chính người đó. **Không dùng model nhận diện cảm xúc** (hướng 2) để chấm nhân viên.
- Thêm khối **"Thể hiện qua video" tối đa 10% điểm phiên**, gồm 3 tiêu chí: hướng nhìn (4%), nét mặt cởi mở khi
  mở đầu/chốt (3%), ổn định nét mặt và tư thế khi đáp phản đối (3%).
- Dữ liệu không đủ chất lượng (thiếu sáng, mất mặt, ít lượt) thì **không chấm và chia lại trọng số**, không trừ điểm.
  Không camera hoặc không đồng ý xử lý hình ảnh cũng vậy.
- Trước khi tính điểm thật: chạy song song ở 0%, so với Trưởng nhóm chấm tay trên ≥ 30 phiên, rồi mới mở 5% → 10%.

## 1. Hiện trạng

Face Landmarker chạy trên CPU server sau cuộc gọi, ~2 khung/giây khi Sale nói, rồi xóa ảnh. Mỗi lượt lưu tỷ lệ
thấy mặt, cười (`mouthSmile ≥ 0,5`), hạ chân mày (`browDown ≥ 0,6`), nhìn ra ngoài khung (|yaw| > 25° hoặc
|pitch| > 20°) và các đoạn đáng chú ý. Ngưỡng là **tuyệt đối**, không hiệu chỉnh theo vị trí camera hay khuôn mặt
từng người; chưa dùng hệ số hướng mắt `eyeLook*`.

## 2. So sánh hướng tiếp cận

| | **H1. Blendshape + luật** (đề xuất) | **H2. Model nhận diện cảm xúc** | H3. Đơn vị cử động AU (tham khảo) |
|---|---|---|---|
| Ví dụ | MediaPipe Face Landmarker (đang chạy) | HSEmotion EfficientNet-B0/B2 trên AffectNet | OpenFace, Py-Feat |
| Đầu ra | 52 hệ số cử động + ma trận hướng đầu | Nhãn: vui, buồn, giận, sợ, khinh, ghê, ngạc nhiên, trung tính | Cường độ AU theo FACS |
| Độ chính xác công bố | Landmark: sai số chuẩn hóa 2,71%, gần mức người gán nhãn 2,56%; blendshape chỉ có đánh giá định tính, model card cảnh báo giảm khi thiếu sáng, che mặt [1] | AffectNet 8 lớp: ~61% (B0), ~63% (B2) [2]; tốt nhất ~67% ở 7 lớp [3]; sang bộ dữ liệu khác giảm ~14 điểm [3] | Không đo trong nghiên cứu này |
| Ý nghĩa của "đúng" | Đúng cử động (miệng cong, đầu quay) | Khớp nhãn người gán từ ảnh, **không phải** cảm xúc thật: người giận chỉ cau mày khoảng 25% lúc [4] | Đúng cử động cơ mặt |
| Chi phí CPU | ~28 ms/khung, đã chạy (STATUS) | +20,4 ms/khung B0 1 luồng, 14,5 ms 2 luồng; B2 42,7 / 28,3 ms (đo 04/11, Intel Core 7 240H, trọng số ngẫu nhiên cùng kiến trúc) | Tương đương H2 trở lên, thêm phụ thuộc |
| Chi phí mỗi phiên | ~120 khung → ~3,4 s CPU; phần luật không đáng kể | +~2,4 s CPU (B0); VM 2 vCPU ~30 USD/tháng → < 0,0001 USD/phiên | — |
| Pháp lý | Chỉ phát hiện cử động "dễ thấy" (cười, cau mày) không bị coi là nhận diện cảm xúc, nếu không dùng để suy ra cảm xúc [11] | **Bị cấm ở EU** từ 02/02/2025 khi suy luận cảm xúc nhân viên/người học [5]; Microsoft đã gỡ tính năng này khỏi Azure Face năm 2022 [6] | Như H1 nếu chỉ báo cử động |
| Thiên lệch | Lệch theo camera, ánh sáng, kính (giảm bằng hiệu chỉnh cá nhân) | Có bằng chứng gán cảm xúc tiêu cực hơn cho người da đen [7]; dữ liệu huấn luyện lệch nhân khẩu [8] | Tương tự |
| Kết luận | **Dùng**, chấm hành vi, hiệu chỉnh theo người | **Không dùng** để chấm Sale | Chưa cần |

Chi phí tiền không phải trở ngại; ràng buộc thật là VM 2 vCPU dùng chung (hậu kiểm camera chạy từng phiên một).
Giấy phép AffectNet chỉ cho nghiên cứu và giáo dục phi thương mại [12], nên dùng model huấn luyện trên nó trong sản phẩm
thu phí cần kiểm tra pháp lý thêm.

## 3. Tiêu chí đề xuất

Chỉ tính trong **lượt Sale nói** (lúc trình duyệt chụp khung). Mọi ngưỡng so với **đường nền của chính phiên**.
Tên tiêu chí và nhận xét chỉ mô tả hành vi, không dùng từ "tự tin", "lo lắng", "căng thẳng".

| Tiêu chí | Trọng số trong phiên | Đo thế nào | Điểm 0–100 |
|---|---|---|---|
| **Hướng nhìn về phía khách** | 4% | Khung "nhìn màn hình" khi đầu lệch ≤ 12° ngang, ≤ 10° dọc so với đường nền và hướng mắt `eyeLook*` lệch ≤ 0,35. Ghi riêng các đoạn nhìn chỗ khác ≥ 3 s liên tục (thường là đọc ghi chú) để góp ý | Tỷ lệ ≤ 20% → 0, ≥ 60% → 100, tuyến tính ở giữa. Không đòi 100% vì người nói thường nhìn đi rồi nhìn lại, người nghe nhìn người nói nhiều hơn [9] |
| **Nét mặt cởi mở khi mở đầu và chốt** | 3% | Lượt đầu và lượt cuối có cười (`mouthSmile` ≥ max(0,35; nền + 0,2)) ở ≥ 20% số khung | 100 × tỷ lệ lượt then chốt đạt. Mặt bình thường ở lượt giá, pháp lý, phản đối **không bị trừ**. Không chấm "nụ cười thật/giả" |
| **Ổn định nét mặt và tư thế khi đáp phản đối** | 3% | Lượt ngay sau câu khách hoài nghi/khó chịu/bối rối (`customer_expressions`). Không ổn định nếu hạ chân mày ≥ max(0,5; nền + 0,25) từ 2 khung liền, hoặc đầu dao động > max(4°, 2 × mức của chính người đó ở lượt bình thường) | 100 × tỷ lệ lượt ổn định. Không có lượt phản đối có camera thì bỏ tiêu chí |

Điểm khối = trung bình có trọng số các tiêu chí đo được (4 : 3 : 3, chia lại khi thiếu tiêu chí).
Điểm góp vào phiên = điểm khối × 10%. Sai hoàn toàn cả khối cũng chỉ lệch tối đa 10/100 điểm.

**Cổng chất lượng:** ≥ 40 khung, ≥ 3 lượt có camera, thấy mặt ≥ 70% số khung. Không đạt thì ghi
"không đủ dữ liệu", không chấm. Đường nền lấy từ các khung có đầu lệch ≤ 20° ngang, ≤ 25° dọc so với camera;
dưới 30% khung như vậy thì không chấm hướng nhìn.

**Khi đưa vào rubric:** khối là tiêu chí đo bằng code, không do LLM chấm; chỉ có ở cuộc gọi video đã đồng ý xử lý
hình ảnh; lead bật/tắt theo công ty; không bao giờ là lý do duy nhất để trượt; Sale xem được khung và số đo đã dùng.

## 4. Giới hạn và rủi ro

- **Không suy luận tâm lý.** Webcam chỉ đo cử động và hướng đầu/mắt, không biết Sale cảm thấy gì hay có tự tin
  không [4]. Báo cáo và LLM viết nhận xét chỉ mô tả hành vi, như `vision_review.py` đang làm.
- **Pháp lý.** EU cấm suy luận cảm xúc người lao động và người học từ 02/02/2025, trừ lý do y tế/an toàn [5].
  Việt Nam: Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP có hiệu lực từ 01/01/2026, xếp
  dữ liệu sinh trắc học vào nhóm nhạy cảm và yêu cầu báo rõ cho người dùng khi xin đồng ý [10]. Ảnh khuôn mặt dùng
  để đo cử động có thuộc "sinh trắc học" không cần bộ phận pháp lý xác nhận; nên xử lý như dữ liệu nhạy cảm.
- **Đồng ý.** Cần đồng ý riêng cho việc tính điểm (khác với ghi chú luyện tập), lưu phiên bản nội dung và thời điểm
  ở backend; từ chối thì vẫn gọi video và vẫn chấm phần còn lại.
- **Camera và ánh sáng.** Camera rời đặt lệch làm ngưỡng tuyệt đối đọc thành "nhìn ra ngoài" (xem mục 5); thiếu sáng
  làm mất mặt. Hiệu chỉnh theo người và cổng chất lượng giảm rủi ro nhưng không loại bỏ được. Production nên lấy
  đường nền bằng 2 giây "nhìn vào khách" ở bước kiểm tra camera, thay cho đường nền suy từ cả phiên.
- **Khác biệt cá nhân và văn hóa.** Kính, khăn che đầu, khác biệt hoặc tổn thương cơ mặt, lác mắt, người không quen
  nhìn thẳng; chuẩn mực ánh nhìn khác nhau theo văn hóa và vai vế. Cần cách khiếu nại và lead duyệt lại.
- **Lách luật.** Sale có thể cười và nhìn camera một cách máy móc. Trọng số nhỏ và chỉ chấm thời điểm then chốt
  hạn chế động cơ này.

## 5. Prototype và kết quả trên phiên mô phỏng

Mã ở [eval/expression_scoring/](../../eval/expression_scoring/), test ở
[test_expression_scoring.py](../../tests/test_expression_scoring.py).
**Mức A** chấm từ mẫu từng khung có hiệu chỉnh (production phải giữ thêm `eyeLook*` và hướng đầu từng khung,
không cần lưu ảnh). **Mức B** chấm từ `SessionTurn.vision` đang lưu, ngưỡng tuyệt đối, chạy được trên phiên thật ngay.
Phiên mô phỏng có 8 lượt Sale, 2 khung/giây; mức B lấy từ chính `summarize()` của production.

**Đây là dữ liệu mô phỏng, không phải người thật.** Kết quả chỉ kiểm logic và độ nhạy của tiêu chí, không ước lượng
được độ chính xác. Chưa chạy trên phiên thật vì máy làm việc không có database; lệnh ở cuối mục.

| Phiên mô phỏng | Mức | Hướng nhìn | Mở đầu/chốt | Ổn định | Khối | Điểm /100 | Khối qua 20 seed |
|---|---|---|---|---|---|---|---|
| Chủ động | A | 100 | 100 | 100 | 100 | 10,0 | 90–100 |
| | B | 100 | 100 | 100 | 100 | 10,0 | 100 |
| Đọc kịch bản (cúi đọc từng đoạn dài) | A | 37 | 0 | 100 | 45 | 4,5 | 32–52 |
| | B | 59 | 0 | 100 | 54 | 5,4 | 49–58 |
| Hạ chân mày, đầu dao động khi bị phản đối | A | 100 | 100 | 0 | 70 | 7,0 | 70 |
| | B | 100 | 100 | 0 | 70 | 7,0 | 70–90 |
| Camera rời đặt lệch (18° ngang, 22° dọc) | A | 100 | 100 | 100 | 100 | 10,0 | 90–100 |
| | B | **0** | 100 | 100 | 60 | 6,0 | 60 |
| Phòng tối (thấy mặt 44% khung) | A, B | không đủ dữ liệu | — | — | — | không chấm | không chấm |

Nhận xét:

- Ngưỡng tuyệt đối (mức B) chấm người **nhìn màn hình bình thường nhưng camera đặt lệch** là 0 điểm hướng nhìn;
  mức A hiệu chỉnh theo người cho 100. Đây là lý do không nên tính điểm từ dữ liệu đang lưu.
- Mức A nhạy hơn với việc cúi đọc kịch bản (37 so với 59) và nêu được 5 đoạn cúi đọc ≥ 3 giây để góp ý.
- Tiêu chí ổn định chỉ phản ứng ở lượt đáp phản đối và không bị ảnh hưởng bởi các cú liếc ngắn.
- Phòng tối không bị trừ điểm.

Số thô: [simulated_20261104.json](../../eval/results/expression_scoring/simulated_20261104.json).

```bash
PYTHONPATH=src python -m eval.expression_scoring.run --simulated --out eval/results/expression_scoring/simulated.json
# Phiên thật (chỉ đọc, chỉ mức B), database của môi trường demo:
DATABASE_URL=postgresql://… PYTHONPATH=src python -m eval.expression_scoring.run --tenant DEMO --sessions 3574,3580 --out real.json
```

## 6. Lộ trình đề xuất

1. **Thu dữ liệu (0%).** `summarize()` giữ thêm `eyeLook*` và hướng đầu từng khung (không ảnh); lấy đường nền ở bước
   kiểm tra camera; lưu bằng chứng đồng ý ở backend. Tính khối điểm, chỉ lead xem.
2. **Kiểm chứng.** ≥ 30 phiên video có đồng ý, 2 lead chấm tay 3 tiêu chí. Mở trọng số khi tương quan
   Spearman ≥ 0,6 với điểm lead và không nhóm điều kiện nào (đeo kính, phòng tối, camera rời) bị lệch hệ thống.
3. **Mở 5% rồi 10%** cho công ty tự bật, có cách khiếu nại; theo dõi tỷ lệ "không đủ dữ liệu" và chênh lệch theo nhóm.

## Nguồn

1. Grishchenko và cộng sự, [Blendshapes GHUM: Real-time Monocular Facial Blendshape Prediction](https://arxiv.org/pdf/2309.05782), 2023; [Model Card Blendshape V2](https://dcmpx.remotevs.com/com/googleapis/storage/SL/mediapipe-assets/Model%20Card%20Blendshape%20V2.pdf).
2. [HSEmotion](https://libraries.io/pypi/hsemotion) (Savchenko), độ chính xác AffectNet 8 lớp trong README; [HSEmotion-B0 LiteRT](https://huggingface.co/litert-community/HSEmotion-B0-LiteRT).
3. [POSTER++](https://arxiv.org/pdf/2301.12149) (AffectNet 7 lớp 67,31%, 8 lớp 63,34%); [ExpLLM](https://arxiv.org/pdf/2409.02828) (RAF-DB → AffectNet-7: 51,86% so với 65,93%).
4. Barrett và cộng sự, [Emotional Expressions Reconsidered](https://www.psychologicalscience.org/publications/emotional-expressions-reconsidered-challenges-to-inferring-emotion-from-human-facial-movements.html), *Psychological Science in the Public Interest*, 2019; [tóm tắt ScienceDaily](https://www.sciencedaily.com/releases/2019/07/190718085318.htm).
5. Future of Privacy Forum, [Prohibition of emotion recognition in the workplace and education](https://fpf.org/blog/red-lines-under-eu-ai-act-unpacking-the-prohibition-of-emotion-recognition-in-the-workplace-and-education-institutions/) (EU AI Act Điều 5(1)(f)).
6. Engadget, [Microsoft retires facial recognition AI that could detect emotions](https://www.engadget.com/microsoft-retires-facial-recognition-ai-emotion-detection-183010078.html), 21/06/2022.
7. Rhue, [Racial Influence on Automated Perceptions of Emotions](https://papers.ssrn.com/abstract=3281765), 2018.
8. Xu và cộng sự, [Investigating Bias and Fairness in Facial Expression Recognition](https://arxiv.org/abs/2007.10075), ECCV Workshops 2020.
9. Kendrick & Holler, [Gaze Direction Signals Response Preference in Conversation](https://pure.mpg.de/pubman/item/item_2352806_6/component/file_2399997/Kendrick%20and%20Holler%20-%202017%20-%20Gaze%20Direction%20Signals%20Response%20Preference%20in%20Conv.pdf), 2017 (trích Argyle & Cook 1976).
10. [Nghị định 356/2025/NĐ-CP](https://english.luatvietnam.vn/decree-no-356-2025-nd-cp-dated-december-31-2025-of-the-government-detailing-a-number-of-articles-and-measures-for-the-implementation-of-the-law-on-p-422896-doc1.html); Tilleke & Gibbins, [New Decree Provides Guidance for Vietnam's PDP Law](https://www.tilleke.com/insights/new-decree-provides-guidance-for-vietnams-personal-data-protection-law).
11. EU AI Act, [Recital 18](https://artificialintelligenceact.eu/recital/18/): không gồm việc chỉ phát hiện biểu hiện, cử chỉ dễ thấy (cau mày, cười) trừ khi dùng để suy ra cảm xúc.
12. [AffectNet Academic Use License](https://studylib.net/doc/27680111/affectnet-agreement-v2-30mar2023) (bản sao, không phải trang chính thức của University of Denver).
