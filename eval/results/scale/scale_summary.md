# Scale test — dựng cây kịch bản theo kích thước tài liệu

Nguồn: `eval/results/scale/scale_metrics.csv` · 4 ca đo hợp lệ, 0 ca lỗi · model (provider / trích / dựng): openai / gpt-5.6-terra / gpt-5.6-terra · tối đa 2 vòng sửa.

Cột «Tổng hợp»: phần trăm số từ là biến thể phân khu sinh từ tài liệu thật (xem README) — bậc nhỏ là tài liệu thật, bậc lớn chủ yếu là dữ liệu tổng hợp.

![Đầu vào → đầu ra](fig1_volume.png)
![Lỗi chặn](fig2_blockers.png)
![Hình dáng cây](fig3_shape.png)

## Theo bậc (trung bình các lần đo)

| Bậc | Từ | Tổng hợp | Phần | Claim | Claim/1K từ | Claim được dùng | Nút | Nhánh | A2 | A9 | A6 | C5 | Lỗi chặn sinh → cuối | Vòng sửa | Rớt cổng | JSON bị cắt | Token | Chi phí | Thời gian |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1K (`w01000.md`) | 1.036 | 0% | 2 | 23,0 | 22,2 | 65% | 24,0 | 41,0 | 1,86 | 5,0 | 0,36 | 0,39 | 0,0 → 0,0 | 0,0 | 0/1 | 0 | 20.159 | $0.176 | 91 s |
| 2,7K (`w02500.md`) | 2.688 | 0% | 4 | 68,0 | 25,3 | 41% | 27,0 | 44,0 | 1,76 | 5,0 | 0,27 | 0,37 | 0,0 → 0,0 | 0,0 | 0/1 | 0 | 27.028 | $0.192 | 82 s |
| 5K (`w05000.md`) | 5.036 | 38% | 7 | 102,0 | 20,2 | 24% | 22,0 | 43,0 | 2,15 | 5,0 | 0,24 | 0,31 | 0,0 → 0,0 | 0,0 | 0/1 | 0 | 39.913 | $0.294 | 87 s |
| 10,1K (`w10000.md`) | 10.091 | 69% | 14 | 205,0 | 20,3 | 13% | 24,0 | 42,0 | 1,91 | 5,0 | 0,25 | 0,31 | 0,0 → 0,0 | 0,0 | 0/1 | 0 | 72.636 | $0.531 | 125 s |

## Tự sửa và rớt cổng

- Số vòng sửa để về 0 lỗi chặn — 0 vòng sửa: 4 ca · vẫn còn lỗi chặn sau 2 vòng: 0 ca
- Trung bình số vòng sửa của các ca đạt: 0,00
- Tỷ lệ rớt cổng (hết vòng sửa vẫn còn lỗi chặn): 0/4 (0%)
- Ca có lượt dựng cây trả JSON hỏng / bị cắt vì chạm trần token ra: 0/4

| Lỗi trọng điểm | Tổng ở lần sinh đầu | Tổng sau cùng | Số ca rớt còn lỗi này |
|---|--:|--:|--:|
| A8 | 0 | 0 | 0 |
| A10 | 0 | 0 | 0 |
| B1 | 0 | 0 | 0 |
| C1 | 0 | 0 | 0 |

## Tương quan với số từ (Pearson, theo từng ca đo)

| Chỉ số | r |
|---|--:|
| Số claim | 1,00 |
| Số nút | -0,28 |
| Claim / 1K từ | -0,61 |
| Tỷ lệ claim được nút dùng | -0,91 |
| A6 · độ lẫn nhánh anh em | -0,69 |
| C5 · trùng nội dung | -0,85 |
| Lỗi chặn lần sinh đầu | chưa đủ số đo |
| Tổng token | 1,00 |
| Thời gian | 0,86 |

Ít bậc đo thì r chỉ để định hướng, không có ý nghĩa thống kê.
