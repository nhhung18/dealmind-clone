# Bộ hội thoại bán hàng tiếng Việt (100 ca) dịch từ SalesLLM-10k bằng Hunyuan-MT-7B

Ngày hoàn tất: 10/10/2026 · Phạm vi: **dịch Trung → Việt 100 hội thoại** chọn từ SalesLLM-10k, có kiểm tra tự động.
Chưa chấm điểm bán hàng, chưa có người song ngữ duyệt toàn bộ.
File: [`selling_skill_vi_100.json`](selling_skill_vi_100.json) (100 bản ghi, 1.818 lượt thoại; JSON thụt lề, hội thoại đánh số lượt) ·
chỉ số kiểm định [`qa_100.json`](qa_100.json) · danh sách ca [`selected_100.json`](selected_100.json) ·
bảng thuật ngữ [`glossary.json`](glossary.json).
Nguồn: [Bairong-Xdynamics/Benchmarking-LLM-Realistic-Selling-Skill](https://github.com/Bairong-Xdynamics/Benchmarking-LLM-Realistic-Selling-Skill)
(giấy phép MIT).

## 1. Kết luận

| Chỉ số (đo bằng mã, không dùng mô hình chấm) | Kết quả |
|---|---:|
| Bản ghi dịch xong | 100/100 |
| Bản ghi **đạt toàn bộ kiểm tra tự động** | **75/100** |
| Lượt thoại còn bị đánh dấu lỗi | 40/1.818 (2,2 %) |
| Còn sót chữ Hán (lời thoại, hồ sơ, sản phẩm, prompt) | 0 |
| Lượt thoại rỗng | 0 |
| Tiền bị đổi sang đồng Việt Nam / đô la | 1 / 3 lượt (lần dịch đầu: 234 / 25) |
| Tỉ lệ độ dài Việt/Trung theo ký tự | trung vị 4,55, thấp nhất 3,17 (không có dấu hiệu cắt cụt) |
| Sale xưng hô sai (tôi/bạn/quý khách) | 0 |
| Mô hình dịch | `tencent/Hunyuan-MT-7B` (mã nguồn mở), không dùng GPT |
| Chi phí | 0 USD: GPU 2×T4 miễn phí của Kaggle, khoảng 5,5 giờ cho mọi vòng |

**Khuyến nghị dùng:**
- Làm bộ vàng nghiêm ngặt: lọc `translation.checks_passed == true` (75 ca).
- Dùng cả 100 ca: bỏ qua các lượt có trong `translation.errors`.

Bộ này hợp để luyện và đánh giá hội thoại bán hàng tiếng Việt. Nó chưa hợp làm chuẩn thuật ngữ bảo hiểm/ngân hàng chính xác từng chữ (mục 6).

## 2. Chọn 100 ca

Lấy từ 10.000 bản ghi sau khi lọc chất lượng:
- Hồ sơ khách đủ 4 mục, có giới tính và tuổi.
- Mô tả sản phẩm 40–3.500 ký tự.
- Từ 8 lượt đến trần theo mức khó: dễ/trung bình 20, khó 26, rất khó/đối kháng 30.
- Khách mở đầu, sale kết thúc, không có lượt rỗng.
- Lượt khách chốt quyết định nằm trước lượt cuối.

Sau đó chọn tham lam để đa dạng.

| Mặt | Phân bố |
|---|---|
| Danh mục | hàng hóa 49 · tiền gửi ngân hàng 24 · bảo hiểm 24 · cổ phiếu 2 · quỹ 1 |
| Mức khó | dễ 21 · trung bình 26 · khó 24 · rất khó 14 · đối kháng 15 |
| Khách | nam 62 / nữ 38 · <35 tuổi 29 · 35–49 tuổi 42 · 50–59 tuổi 16 · 60+ tuổi 13 |
| Kịch bản khớp sản phẩm | có 73 · không 11 · không rõ 16 |
| Độ đa dạng | 100 sản phẩm khác nhau · 69 nghề nghiệp · 39 địa phương |

## 3. Chọn mô hình

Máy dev chỉ có GPU 2 GB nên mọi lần chạy diễn ra trên Kaggle (2×Tesla T4, vLLM 0.10.2, fp16, chia tensor 2 GPU, CUDA graph).
Hai mô hình mở được thử trên 3 ca (đối kháng, trung bình, dễ), mỗi ca 8 lượt đầu:

| | Hunyuan-MT-7B | Qwen3-32B-AWQ |
|---|---|---|
| Loại | Mô hình dịch chuyên dụng (Tencent; hạng nhất 30/31 cặp ngôn ngữ ở WMT25) | Mô hình ngôn ngữ đa năng, lượng tử 4 bit |
| Thời gian mỗi ca | 55–108 s | 440–1.509 s |
| Kết quả | Dịch đủ 3/3 ca, câu tự nhiên, giữ số liệu | 3/3 ca trả JSON rỗng, không dùng được |

Chọn Hunyuan-MT-7B, dùng đúng mẫu prompt chính thức `把下面的文本翻译成越南语，不要额外解释。`.

## 4. Quy trình dịch

Hunyuan-MT là mô hình dịch thuần, không nhận chỉ thị kiểu "xưng hô thế nào" hay "dùng thuật ngữ này". Vì vậy quy trình kiểm soát ở **câu nguồn** và kiểm tra ở **bản dịch**.

1. **Trước khi dịch** (thay ngay trong câu tiếng Trung, mô hình giữ nguyên chữ Latin):
   - Khai triển số: `50万` → 500,000; `10万4千` → 104,000; `3万2` → 32,000; `十四万四` → 144,000. `一两千` giữ nguyên.
   - Tiền: `129块`, `元` → "tệ". `150斤` → "150 cân".
   - Đại từ theo tuổi/giới của khách, cố định cho cả bản ghi:
     - Dưới 50 tuổi: sale gọi khách "anh/chị", tự xưng "em".
     - 50–59 tuổi: "chú/cô", sale tự xưng "cháu".
     - 60 tuổi trở lên: "bác", sale tự xưng "cháu".
     - Lời chào và từ gọi `阿姨/叔叔` cũng theo đại từ đã chốt.
   - Thuật ngữ trong `glossary.json` (khoảng 300 mục), ghim **theo danh mục**. Ví dụ `定期` là "có kỳ hạn" ở tiền gửi nhưng là "định kỳ" ở bảo hiểm/hàng hóa.
2. **Sau khi dịch**, sửa bằng quy tắc:
   - "129 đồng" / "398 đô la" → "tệ" khi con số có trong câu nguồn.
   - "tôi/bạn/quý khách" trong lời sale → đại từ đã chốt.
   - `豁免` bị dịch "miễn phí" → "miễn đóng phí" (khi nguồn không có `免费`).
3. **Kiểm tra từng lượt:**
   - Không sót chữ Hán.
   - Đủ mọi con số của nguồn. Chấp nhận số viết bằng chữ và `9折` → "giảm 10%".
   - Tỉ lệ độ dài.
   - Tiền không bị đổi sang đồng/đô la.
   - Khách không tự xưng "em".
   - `活期/定期` không bị dịch ngược nghĩa.
   - Không chuyển sang ngôi thứ ba ("bên họ", "anh ấy") khi nguồn nói thẳng `你/您`.
   - `斤` không thành "kg".
4. **Lượt lỗi:** dịch lại tối đa 3 lần, nhiệt độ 0,3 → 0,7 → 0,9. Vẫn lỗi thì dịch **từng câu** rồi giữ bản ít lỗi hơn.
5. **Vòng sửa riêng:** sau lần dịch cuối, chỉ dịch lại các lượt còn lỗi, giữ nguyên lượt đã đạt. Chạy 3 vòng, dừng khi vòng cuối chỉ sửa thêm 5 lượt.

## 5. Kết quả qua các vòng

Cả bảng đo bằng **cùng một bộ kiểm tra cuối cùng**, nên các vòng so sánh được với nhau:

| Vòng | Thay đổi chính | Lượt lỗi / 1.818 | Bản ghi sạch |
|---|---|---:|---:|
| Dịch lần 1 | Ghim đại từ + thuật ngữ; cổng dịch ngược | 347 | 25 |
| Dịch lần 2 | Ghim tiền "tệ", lời chào; bỏ cổng dịch ngược | 249 | 38 |
| Dịch lần 4 | Sửa khai triển số, từ gọi thân tộc, ghim theo danh mục, thêm 43 thuật ngữ | 129 | 51 |
| Sửa vòng 1 | Số chữ Hán, nhãn "đồng/đô la" → "tệ", dịch từng câu | 62 | 70 |
| Sửa vòng 2 | Kiểm tra số không còn bị `万一` làm tắt | 45 | 74 |
| Sửa vòng 3 + chuẩn hóa `豁免` | Kiểm tra ngôi thứ ba, `斤`; `活期/定期` chỉ xét ở tiền gửi | **40** | **75** |

Kết quả lần dịch 3 không dùng: lần 4 được đẩy lên khi lần 3 đang chạy, sau khi bổ sung thuật ngữ. Cổng dịch ngược ở lần 1 (dịch Việt → Trung rồi so) đã bị bỏ vì báo động giả:
- Trung vị F1 chỉ 0,26.
- Một bản dịch tốt vẫn bị chấm 0.
- Nó làm 686 lượt bị dịch lại vô ích.

## 6. Đọc kiểm thủ công và lỗi còn lại

Phạm vi đã đọc:
- Đối chiếu Trung–Việt **một phần** (6–8 lượt mỗi hội thoại) ở 6 hội thoại: ngân hàng khó, bảo hiểm dễ/rất khó, hàng hóa đối kháng/trung bình.
- Ví dụ của mọi nhóm lỗi mà bộ kiểm tra bắt được.

Chưa có người song ngữ đọc hết 1.818 lượt.

**Tốt:**
- Câu tự nhiên, đúng ý.
- Giữ lãi suất, kỳ hạn, giá, phần trăm.
- Xưng hô nhất quán trong cả bản ghi.
- Tên riêng Latin giữ nguyên (On-Stage, Panasonic KX-FP7000, Little by Little Treasure).

**Lỗi còn lại đã biết:**

| Nhóm | Quy mô | Ví dụ |
|---|---|---|
| Thiếu số / bỏ ý | 19 lượt + 5 trường hồ sơ/sản phẩm | Câu `换新的24小时…` bị bỏ; `数字配送` (giao bản số) thành "giao qua bưu điện" |
| `活期/定期` mất hoặc lệch nghĩa | 16 lượt (tiền gửi) | `按活期算` thành "tính lãi theo mức không cố định" |
| Tiền đổi sang đô la/đồng | 4 lượt | "398 đô la" khi nguồn là `元` |
| Ngôi thứ ba, `斤` thành kg | 1 + 1 lượt | "bên họ cung cấp…", "150 kg" (đúng là 75 kg) |
| Thuật ngữ không đồng nhất (không bị đánh dấu) | Nhiều | `重疾` lúc "bệnh hiểm nghèo", lúc "bệnh nặng"; `到期` có lúc "hạn chót"; `金属疲劳` thành "mài mòn" |
| Khách 50+ tự xưng "tôi" thay vì "chú/cô/bác" (không bị đánh dấu) | 19 lượt | Vẫn tự nhiên, không sai nghĩa |
| Tên sản phẩm phiên âm khác nhau giữa các lượt (chưa đo trên bản cuối) | Thấy ở bản thử | "An Khang Vô Ưu" / "An Kang Wu You" |

Độ khớp tuyệt đối với glossary là 62,5 %. Phần lớn chỗ lệch là diễn đạt khác nhưng đúng nghĩa, ví dụ `轻症` thành "…giai đoạn đầu" (109/112) hay `续存` thành "tự động gia hạn". Đây không phải dịch sai.

## 7. Giới hạn khi dùng cho chấm điểm kép

- Bộ chấm ý định SaleIntent-BERT của bài gốc huấn luyện trên tiếng Trung. Cần bộ phân loại ý định tiếng Việt, hoặc chấm ý định bằng LLM, trước khi tính điểm kép 0,6 × ý định + 0,4 × LLM judge trên bộ này.
- Hai system prompt được dựng lại từ mẫu tiếng Việt (`templates/*_vi.txt`) với các ô điền đã dịch, không dịch máy. Mẫu tiếng Anh dựng lại khớp từng byte với bản gốc ở 9.998/10.000 bản ghi.
- Bối cảnh vẫn là Trung Quốc: tiền "tệ", ngân hàng/công ty Trung Quốc, địa danh Trung Quốc. Không Việt hóa nội dung.
- Kiểm tra tự động không phát hiện được dịch sai nghĩa mà vẫn đủ số và đúng thuật ngữ. Muốn dùng làm chuẩn công bố cần người song ngữ duyệt, ưu tiên 25 ca chưa sạch.

## 8. Cấu trúc một bản ghi

Giữ nguyên các trường của SalesLLM-10k:
- `id`, `category`, `difficulty`, `buy_propensity`, `soft_user_made_decision_turn`
- `user_persona`, `scenario.person_info`, `product.product_info`, `alignment_reason`
- `messages` (`user` = khách, `assistant` = sale)
- `user_system_prompt`, `assistant_system_prompt`

Thêm các trường:
- `language: "vietnamese"`, `source_language`
- `translation`, gồm:
  - `model`
  - `attempts`
  - `checks_passed`
  - `errors`: danh sách lỗi theo lượt, dạng `"message 12: …"`
  - `repaired_messages`: các lượt đã dịch lại ở vòng sửa
  - `source`

## 9. Chạy lại

```bash
# Cài SDK tùy chọn: pip install -r eval/requirements-translation.txt
# 1. Đẩy 100 ca + công cụ dịch lên Kaggle và dịch (cần KAGGLE_API_TOKEN trong .env, không gửi khóa nào khác)
python eval/kaggle_job.py push --mode run --model hunyuan --strategy mt --graphs --max-seqs 32 --max-len 4096
python eval/kaggle_job.py status
python eval/kaggle_job.py fetch          # → eval/datasets/selling_skill_vi/kaggle_out/

# 2. Chỉ dịch lại các lượt còn lỗi (lặp lại khi cần)
python eval/kaggle_job.py push --mode repair --previous eval/datasets/selling_skill_vi/kaggle_out/translated.jsonl \
    --model hunyuan --graphs --max-seqs 32 --max-len 4096

# 3. Sửa nhãn bằng quy tắc + kiểm tra lại (không cần GPU), rồi gom bản cuối và chỉ số
D=eval/datasets/selling_skill_vi
python eval/translate_selling_vi.py mt-repair --translated $D/kaggle_out/translated.jsonl --out $D/checked.jsonl
python eval/translate_selling_vi.py package --translated $D/checked.jsonl --out $D/selling_skill_vi_100.json --qa-out $D/qa_100.json
```

Mã: `eval/translate_selling_vi.py` (dịch, kiểm tra, sửa, đóng gói), `eval/kaggle_job.py` (đẩy/theo dõi/tải),
`kaggle/mt_job.py` (notebook Kaggle). Test offline: `tests/test_translate_selling_vi.py`, `tests/test_translate_selling_vi_mt.py`.
Kết quả trung gian của từng vòng (`kaggle_out*/`) không commit.
