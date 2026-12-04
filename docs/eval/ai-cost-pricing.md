# DealMind — Chi phí AI và cơ sở định giá tháng

Đo thật ngày 13/10/2026; 98 response thành công: 86 OpenAI + 12 ElevenLabs. Usage × giá công khai: **0.30179782 USD**; giữ thêm **0.09384450 USD** cho một lỗi kết nối sandbox, tổng bảo thủ **0.39564232 USD**. Chưa đối soát hóa đơn/số dư; không gọi con số này là tiền đã bị trừ. Tỷ giá kế hoạch **26,000 VND/USD**, không phải tỷ giá giao dịch.

## 1. Model và kết quả đo

| Công việc thực tế | Model / đơn giá Standard, USD mỗi triệu đơn vị | Nguồn |
| --- | --- | --- |
| Trích claim, sinh/sửa cây | `gpt-5.6-terra`: input/cache/write/output **2 / 0.20 / 2.50 / 12** | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| Chấm cuối phiên | `gpt-4.1`: input/cache/output **2 / 0.50 / 8** | [OpenAI](https://developers.openai.com/api/docs/models/gpt-4.1) |
| Khách AI; router/classifier hậu kiểm | `gpt-4.1-mini`: **0.40 / 0.10 / 1.60** | [OpenAI](https://developers.openai.com/api/docs/models/gpt-4.1-mini) |
| Fact-check, biến `MODEL_NAME` | `gpt-6-luna`: input/cache/write/output **0.10 / 0.01 / 0.125 / 0.50** | [OpenAI](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| Nạp tài liệu + query embedding | `text-embedding-3-small`: **0.02 / triệu token** | [OpenAI](https://developers.openai.com/api/docs/models/text-embedding-3-small) |
| TTS thực tế khi có OpenAI key | `tts-1`: **15 / triệu ký tự**; không lấy `TTS_MODEL` của nhánh Gemini | [OpenAI](https://developers.openai.com/api/docs/models/tts-1) |
| STT primary của `auto` | ElevenLabs `scribe_v2`: **0.22 USD/giờ** | [ElevenLabs](https://elevenlabs.io/pricing/api) |

LLM = [(prompt − cache − write) × input + cache × cached + write × cache-write + completion × output] / 1e6. Completion đã chứa reasoning, không cộng lần hai. Các response LLM xác nhận đúng model yêu cầu và tier mặc định; giá trên áp short context, chưa gồm thuế/vùng/hợp đồng riêng.

| Mẫu đo | Chi phí USD | Kết quả thật |
| --- | ---: | --- |
| Trích 4 tài liệu mẫu, 29 claim hợp lệ | 0.03794000 | Tài liệu Sunrise giả lập: [samples.py](../src/scenario/samples.py) |
| Dựng cây mới, sau trích claim | 0.09038050 | 1 lần dựng; 26 nút/43 cạnh; gate có điều kiện, **5 cảnh báo** cần lead xem |
| **Trích claim + cây mới** | **0.12832050** | Đã gồm phí ghi cache; chưa có vòng tự sửa ở mẫu này |
| Sửa AI: chỉnh một claim rồi dựng lại | 0.08969480 | 1 lần dựng; 23 nút/46 cạnh; gate có điều kiện, **2 cảnh báo** |
| **Voice 12 lượt sale** | **0.06348752** | Khách + 12 classifier + 12 fact-check + grader + query embedding + STT/TTS; có đủ 12 điểm lượt |
| Phần tương đương chat trong cùng transcript | 0.03498134 | Tách phần STT/TTS khỏi mẫu voice, **không phải một lần chạy chat riêng** |
| Embedding 4 tài liệu, 1,250 token | 0.00002500 | Không cộng query embedding lại vào ingestion |

Voice thực đo **65.6375 giây sale/STT + 106.5125 giây khách/TTS = 172.15 giây audio**, **1,633 ký tự TTS khách**. STT **0.00401118**, TTS khách **0.02449500 USD**. Giọng sale tổng hợp làm đầu vào **0.01603500 USD** là chi phí đo, loại khỏi giá thành sản phẩm. Tổng đợt còn chứa một lượt voice dở dang và lần embedding ban đầu; không gán chúng vào một phiên hoàn chỉnh.

Đo bằng các hàm production `generator`, `practice_chat`, `evaluation.classify_has_claim`, `fact_check._fact_check`, `scoring.generate_grade`; RAG dùng embedding thật và cosine trong RAM. Phạm vi đo chưa bao gồm API/browser/micro end-to-end. Rubric/persona/tài liệu demo; điểm số không chứng minh chất lượng ở khách hàng thật. WAV streaming đo bằng byte PCM thực, không dùng số frame placeholder trong header.

## 2. Dự báo hành vi và tổng chi phí công ty/tháng

**Giả định kế hoạch, chưa phải hành vi trung bình đo từ khách hàng.** Công ty nhỏ/vừa/lớn: **8/25/75 sale**, **1/3/8 dự án**. 4.33 tuần/tháng, 12 lượt sale/phiên; voice là kênh chính theo quyết định chủ sản phẩm.

| Đầu vào mỗi dự án, trừ chỉ số sale | Ít | Cơ sở | Cao điểm |
| --- | ---: | ---: | ---: |
| Sale luyện mỗi tuần / phiên mỗi sale hoạt động mỗi tuần | 50% / 3 | 80% / 6 | 100% / 10 |
| Voice nhỏ / vừa / lớn | 60% / 70% / 80% | 80% / 85% / 90% | 90% / 95% / 100% |
| Cây mới / cây cũ cần chỉnh / lần sửa mỗi cây mới hoặc cây cần chỉnh | 1 / 1 / 0.5 | 2 / 2 / 1 | 4 / 4 / 2 |
| Retry kỹ thuật trên tổng sinh + sửa | 10% | 20% | 50% |
| Tài liệu mới + cập nhật; token embedding mỗi tài liệu | 1 + 1; 8,000 | 2 + 3; 8,000 | 5 + 10; 8,000 |

Dự toán bỏ lợi ích cache: **chat 0.04108694, voice 0.06959312 USD/phiên**; giữ phí ghi cache cho phần có thể ghi. Cây mới **0.12832050**, sửa **0.09437300 USD/lần** sau tái định giá cache; mỗi retry dự phòng theo mức lớn hơn của hai loại. Đây là phép tính lại usage thật, không phải API đã thu số tiền không cache này.

Phiên = ceil(sale × tỷ lệ luyện × phiên/tuần × 4.33). Sửa = (cây mới + cây cũ cần chỉnh) × lần sửa/cây; retry = (mới + sửa) × tỷ lệ retry. Ingestion = dự án × số tài liệu × 8,000 × (1 + retry) × 0.02/1e6. **C_AI = phiên + sinh/sửa/retry + ingestion**; không tính sửa tay không gọi AI. Dùng tỷ lệ voice kỳ vọng chưa làm tròn khi tính tiền.

| Công ty / mức dùng | Phiên | Sinh / sửa / retry | Phiên USD | Cây USD | Nạp USD | **Tổng USD** | **VND** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nhỏ / Ít | 52 | 1 / 1 / 0.2 | 3.0259 | 0.2484 | 0.000352 | **3.27** | **85,140** |
| Nhỏ / Cơ sở | 167 | 2 / 4 / 1.2 | 10.6699 | 0.7881 | 0.000960 | **11.46** | **297,935** |
| Nhỏ / Cao điểm | 347 | 4 / 16 / 10 | 23.1596 | 3.3065 | 0.003600 | **26.47** | **688,212** |
| Vừa / Ít | 163 | 3 / 3 / 0.6 | 9.9497 | 0.7451 | 0.001056 | **10.70** | **278,092** |
| Vừa / Cơ sở | 520 | 6 / 12 / 3.6 | 33.9649 | 2.3644 | 0.002880 | **36.33** | **944,636** |
| Vừa / Cao điểm | 1,083 | 12 / 48 / 30 | 73.8257 | 9.9194 | 0.010800 | **83.76** | **2,177,653** |
| Lớn / Ít | 488 | 8 / 8 / 1.6 | 31.1792 | 1.9869 | 0.002816 | **33.17** | **862,392** |
| Lớn / Cơ sở | 1,559 | 16 / 32 / 9.6 | 104.0516 | 6.3049 | 0.007680 | **110.36** | **2,869,469** |
| Lớn / Cao điểm | 3,248 | 32 / 128 / 80 | 226.0384 | 26.4516 | 0.028800 | **252.52** | **6,565,491** |

Onboarding riêng một lần: 20 tài liệu + 8 cây/dự án, cùng sửa/retry theo mức dùng. Ở cao điểm cộng **4.081178 USD/dự án**; tháng đầu cao điểm nhỏ/vừa/lớn thành **30.55 / 96.00 / 285.17 USD**. Không cộng onboarding vào tháng duy trì.

Mẫu cây chỉ gồm bốn tài liệu/2,265 ký tự; mẫu phiên chỉ có 172.15 giây audio. Dự báo token ingestion 8,000/tài liệu **không chứng minh** chi phí trích claim/sinh cây cho thư viện lớn bằng mẫu nhỏ. Bảng là nhu cầu trước quota; cao điểm có thể vượt phiên/lượt kịch bản. Phiên dài 10–15 phút, nhiều chunk/tài liệu, retry/gate sửa nhiều phải đo bổ sung. Nạp PDF chữ/TXT/Markdown chưa có OCR trả phí; CPU/storage thuộc vận hành.

## 3. Bảng giá và cơ sở định giá tháng

Giá tháng dựa trên chi phí mẫu 12 lượt sale và dự phòng sử dụng từng dịch vụ. Các gói trả phí đăng ký hoặc nâng cấp qua Stripe; quota riêng theo tháng, không hiển thị USD/credit chung cho công ty.

| Gói | **VND/tháng** | Users / storage | Phiên | STT phút | TTS ký tự | Lượt kịch bản | Token nạp |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Free | **0** | 3 / 20 MiB | 30 | 0 | 0 | 4 | 50,000 |
| Standard | **3,390,000** | 15 / 500 MiB | 250 | 600 | 500,000 | 20 | 250,000 |
| Enterprise | **10,190,000** | 45 / 3 GiB | 800 | 3,000 | 1,500,000 | 60 | 1,000,000 |
| Scale | **29,490,000** | 110 / 10 GiB | 2,500 | 5,000 | 5,000,000 | 200 | 4,000,000 |

Cơ sở giá: C_mẫu_quota = quota phiên × 0.04108694 + quota STT giây × 0.22/3600 + quota TTS ký tự × 15/1e6 + quota lượt kịch bản × **0.28311900** + quota nạp token × 0.02/1e6. Lượt kịch bản dự phòng 3 × lần dựng/sửa không cache đắt hơn; **tối đa 1 lần dựng + 2 lần tự sửa theo cấu hình, chưa phát sinh 3 lần ở mẫu đo**. Trích claim hoặc build là một lượt quota; một lần trích nhiều chunk vẫn có thể đắt hơn giả định này.

| Gói | C_mẫu_quota USD | Guard nội bộ USD | COGS khác dự phòng, VND |
| --- | ---: | ---: | ---: |
| Free | 2.366084 | 3 | Không tính margin; chi phí thu hút khách |
| Standard | 25.639114 | 35 | 273,000 |
| Enterprise | 83.376688 | 105 | 819,000 |
| Scale | 252.754471 | 305 | 2,379,000 |

Chính sách định giá, **không phải chi phí vận hành đã đo**: guard = ceil(C_mẫu_quota × 1.20 / 5) × 5 USD; Free làm tròn 1 USD. Dành thêm COGS khác = 30% guard AI, nhắm gross margin 65%; giá tối thiểu = guard × 26,000 × 1.30 / 0.35, làm tròn lên bậc 100,000đ đuôi 90,000đ. Free 0đ cần ngân sách thu hút khách. Gross margin chỉ đạt nếu COGS khác thực tế không vượt phần dự phòng; chưa có hóa đơn hosting/payment/support, chưa suy ra lãi ròng/OPEX/CAC/thuế.

Guard và quota không là bảo đảm dùng hết mọi tổ hợp ở mọi độ dài; khi guard chạm trước quota cần operator xử lý, không hiển thị như khách hết quota công khai. Free có ngân sách nội bộ 3 USD/tenant-tháng cho 30 phiên/4 lượt cây theo mẫu; **khác trần 2 USD của đợt đo**. Đăng ký trả phí có hiệu lực sau khi Stripe xác nhận hóa đơn đã thanh toán; giá gia hạn theo hợp đồng của từng công ty.

## 4. Chứng từ và giới hạn

Chứng từ dưới đây lấy trực tiếp response API, gồm cả request chưa hoàn thành phiên; có request ID OpenAI, usage và phí từng request. ElevenLabs không trả request ID ở các response này: ghi SHA-256 body phản hồi và thời lượng audio; hash là bằng chứng cục bộ, **không thay hóa đơn nhà cung cấp**.

Cần pilot bốn tuần ghi theo tenant: tỷ lệ sale hoạt động, phiên/tuần, voice%, thời lượng/token mỗi phiên, cây mới/sửa/retry/gate và token nạp; tách onboarding. Mẫu này chưa đủ xác nhận trung bình khách hàng, mùa vụ hoặc p95. Các số dự báo và buffer nêu rõ giả định để thay bằng số pilot.

<details>
<summary>Chứng từ từng request — 98 response thành công và 1 lỗi kết nối</summary>

Host OpenAI xác minh `api.openai.com`. Snapshot trả về: `gpt-4.1-2025-04-14`, `gpt-4.1-mini-2025-04-14`, `gpt-5.6-terra`, `gpt-6-luna`. Grader trả điểm cho lượt sale 2/4/6/8/10/12/14/16/18/20/22/24: **30/40/40/40/30/30/30/30/30/40/40/40**; các câu đọc claim liên tiếp là ca đo chi phí, không phải ca chứng nhận kỹ năng.

Ký hiệu model: T=Terra, G=GPT-4.1, M=GPT-4.1-mini, F=GPT-6 Luna, E=embedding-3-small, A=tts-1, S=scribe_v2. LLM usage ghi **prompt/cache-read/cache-write/completion**; reasoning nằm trong completion. TTS là ký tự, STT là giây PCM. Các dòng 8–11 thuộc lần voice dở dang, dòng 12–99 thuộc lần hoàn chỉnh. Chi phí làm tròn 8 chữ số chỉ để hiển thị; tổng tính từ số chưa làm tròn.

| # / tác vụ | Model | Usage | USD | Request ID hoặc SHA-256 body STT |
| --- | --- | --- | ---: | --- |
| 1 / extract | T | APIConnectionError | Chưa xác nhận; giữ 0.09384450 | Không có response/ID |
| 2 / extract | T | 649/0/0/737 | 0.01014200 | `req_b5ab62bae3874222ba8534417fa6c50f` |
| 3 / extract | T | 723/0/0/712 | 0.00999000 | `req_58eca58feaa242e8ae9e98e00e03fddd` |
| 4 / extract | T | 668/0/0/649 | 0.00912400 | `req_4ad17e211afc45069977d057fd0b559f` |
| 5 / extract | T | 616/0/0/621 | 0.00868400 | `req_6b28d5279ef14e99b49abf93a6aa111e` |
| 6 / build | T | 3196/0/3193/6866 | 0.09038050 | `req_7c88e0ff82b149738ac5c3883196e251` |
| 7 / edit | T | 3209/2034/1172/7196 | 0.08969480 | `req_3ac495d1004f4224bdeebbbc13e386ac` |
| 8 / ingestion | E | 1250 token | 0.00002500 | `req_696329defda84bf7a88aa0b5e353a317` |
| 9 / customer | M | 2266/0/0/21 | 0.00094000 | `req_c73f42cdd79542ecad7109019342cfa4` |
| 10 / tts_customer | A | 82 ký tự | 0.00123000 | `req_deb5d53e49e6443d9b1a9ee2784658c4` |
| 11 / tts_fixture | A | 136 ký tự | 0.00204000 | `req_b8e307266cc843f8a222c904760708c4` |
| 12 / ingestion | E | 1250 token | 0.00002500 | `req_a9fe43afb9dd4a1eadf69bb4683e480d` |
| 13 / customer | M | 2266/0/0/32 | 0.00095760 | `req_4489c30430b74c6ca6c94e4f3af37ba8` |
| 14 / tts_customer | A | 114 ký tự | 0.00171000 | `req_678935ca34084e01b8da30ceb9eebf4d` |
| 15 / tts_fixture | A | 136 ký tự | 0.00204000 | `req_49dc062f981048c99f51961faaea200a` |
| 16 / stt | S | 8.8125s | 0.00053854 | `df4012604ad2bc0d0c9b689d8ad0b544c33277b49cd12dd4aad4fbc6b5a308c3` |
| 17 / customer | M | 2964/2048/0/38 | 0.00063200 | `req_b84787641ac54b1eac629710efe9d96a` |
| 18 / tts_customer | A | 91 ký tự | 0.00136500 | `req_bf780260ef184a23bb23a180e0e7a248` |
| 19 / classifier | M | 1003/0/0/6 | 0.00041080 | `req_8e7f3279f5da48e9a25a7b195af7c41c` |
| 20 / query_embedding | E | 44 token | 0.00000088 | `req_5084e97927fd40fe9cce8c86cd0cb6d0` |
| 21 / fact_check | F | 1602/0/1599/45 | 0.00022268 | `req_cb9aa831cee748a9848ed4cc16e69ba3` |
| 22 / tts_fixture | A | 116 ký tự | 0.00174000 | `req_f0db499c15bf4160b8ad03459a06d23b` |
| 23 / stt | S | 7.1750s | 0.00043847 | `ff69341fdc467081b97ae108352a51e8c14db4e06afaf12507f0628b6cd7e089` |
| 24 / customer | M | 3028/2048/0/41 | 0.00066240 | `req_26c6a6c32e0943a5a1822c2ecb8b1536` |
| 25 / tts_customer | A | 117 ký tự | 0.00175500 | `req_c8bd1aacecfc4a91b3a0cd794e1619d7` |
| 26 / classifier | M | 1067/0/0/6 | 0.00043640 | `req_81dc53a409c2407386829723dc1442ea` |
| 27 / query_embedding | E | 53 token | 0.00000106 | `req_0293de3dd5b5405a96c0932662e5b22f` |
| 28 / fact_check | F | 1605/0/1602/54 | 0.00022755 | `req_760aeb9a9ecd4198b98a3e5377b0dc18` |
| 29 / tts_fixture | A | 84 ký tự | 0.00126000 | `req_11edc769113d42e8ba6535000919314f` |
| 30 / stt | S | 5.1625s | 0.00031549 | `892410654d392decda85fa6e7ad692b7da104629a52ab482030c64214d585353` |
| 31 / customer | M | 3089/0/0/54 | 0.00132200 | `req_bfa35754f83b43939f5ffdc055d44053` |
| 32 / tts_customer | A | 135 ký tự | 0.00202500 | `req_6214bf7e1a0a4d35b304ff05f2f2fa55` |
| 33 / classifier | M | 1128/0/0/6 | 0.00046080 | `req_c555587ebc2c4809a057911134788b37` |
| 34 / query_embedding | E | 35 token | 0.00000070 | `req_90a86e784d3343dcaea2a92d02cf7c02` |
| 35 / fact_check | F | 1599/0/1596/58 | 0.00022880 | `req_4be2ebd671614caca43ecc9b932f8894` |
| 36 / tts_fixture | A | 85 ký tự | 0.00127500 | `req_967621f23d944671a663ac76282ff7f4` |
| 37 / stt | S | 5.1625s | 0.00031549 | `5433f646796facaac3be1ea0d66e45879f734c04b36d338ea4403ec595eac923` |
| 38 / customer | M | 3161/2816/0/50 | 0.00049960 | `req_f31c35cea53344fd8fabd623c1e6e569` |
| 39 / tts_customer | A | 125 ký tự | 0.00187500 | `req_65c04a9b3a2c45a19437518fa158aabc` |
| 40 / classifier | M | 1200/0/0/6 | 0.00048960 | `req_84219ae2223548a98973ac99c6971c99` |
| 41 / query_embedding | E | 39 token | 0.00000078 | `req_2400f7c15cc64754b51c5db6afb0e7d5` |
| 42 / fact_check | F | 1598/0/1595/44 | 0.00022168 | `req_b298111bb34d4c289f8cc7ed68ebf4e4` |
| 43 / tts_fixture | A | 74 ký tự | 0.00111000 | `req_8c3ee72ad11d402e976bb0665d7e7481` |
| 44 / stt | S | 4.3125s | 0.00026354 | `dc27527882b7d3a79015d8c5dcaac7fa814a6bbf83e8af5093c4dfb638f91e2f` |
| 45 / customer | M | 3194/1920/0/38 | 0.00076240 | `req_9ffcf8056ed94ea1b14425de532069a5` |
| 46 / tts_customer | A | 84 ký tự | 0.00126000 | `req_6f6980ed8d2142119cdb5e2fbf53b415` |
| 47 / classifier | M | 1233/0/0/6 | 0.00050280 | `req_b352f175ad39497e9053b69d175fe1c2` |
| 48 / query_embedding | E | 34 token | 0.00000068 | `req_df01ff68371644828369df69e7a72b96` |
| 49 / fact_check | F | 1597/0/1594/42 | 0.00022055 | `req_99f6dea3872d4e32b210c9203c5f9ce7` |
| 50 / tts_fixture | A | 74 ký tự | 0.00111000 | `req_669b9eb2e4cd40fda67346993fffb129` |
| 51 / stt | S | 4.4500s | 0.00027194 | `869453f6399b802e63eb941160c2db5ac1151119a4e75a41d4a2b4b854b8004d` |
| 52 / customer | M | 3181/1920/0/50 | 0.00077640 | `req_a41e1e3fefb7484bb15e134eadc656d7` |
| 53 / tts_customer | A | 133 ký tự | 0.00199500 | `req_c347a6affe7b4fd887b50dee5c8e8483` |
| 54 / classifier | M | 1220/0/0/6 | 0.00049760 | `req_8cbc9d22f76540aaadb47488c5b41ddb` |
| 55 / query_embedding | E | 23 token | 0.00000046 | `req_962f355bf5634034819f007f5b127b4b` |
| 56 / fact_check | F | 1591/0/1588/44 | 0.00022080 | `req_7be85aa7b12d4ec6b0879e2411714b09` |
| 57 / tts_fixture | A | 75 ký tự | 0.00112500 | `req_79376bf35a384b4db9c2891b0b9c2a0e` |
| 58 / stt | S | 4.2875s | 0.00026201 | `6cafa514ab8bb940c51d0ee60f2e8777d9a8215308a0e65d50a315ea397e5f00` |
| 59 / customer | M | 3182/1920/0/62 | 0.00079600 | `req_cd755fcc290c4154a606e21f327e37c2` |
| 60 / tts_customer | A | 164 ký tự | 0.00246000 | `req_a823fd4433034e228028f87d4561bb22` |
| 61 / classifier | M | 1221/0/0/6 | 0.00049800 | `req_84f1930d45c047209b136bea0b7aa8e6` |
| 62 / query_embedding | E | 31 token | 0.00000062 | `req_83d8362d8c794912a6be2b7b5d30627d` |
| 63 / fact_check | F | 1597/0/1594/44 | 0.00022155 | `req_5b42b64116854fa0989b6665f9e4630a` |
| 64 / tts_fixture | A | 83 ký tự | 0.00124500 | `req_1c9995baa8174ed48cdcb994267d889f` |
| 65 / stt | S | 4.7875s | 0.00029257 | `7bdde99801f192894f2b5bcb7899b72e9760ba98d2d86e8d0bde23123e8bc5c5` |
| 66 / customer | M | 3187/1920/0/53 | 0.00078360 | `req_5b4aef8208524d518c700709b5581444` |
| 67 / tts_customer | A | 153 ký tự | 0.00229500 | `req_9eb8c6ab29ab41578114b7f0be128083` |
| 68 / classifier | M | 1226/0/0/6 | 0.00050000 | `req_3b8948196d43420a87e75e9233171251` |
| 69 / query_embedding | E | 40 token | 0.00000080 | `req_804c1ea4fecd40ce8da3e0ee811e8704` |
| 70 / fact_check | F | 1597/0/1594/48 | 0.00022355 | `req_db68d8e0f29c4c6f982e46e9479d79dd` |
| 71 / tts_fixture | A | 63 ký tự | 0.00094500 | `req_eac7248fab8a4f93a92dcf937863541a` |
| 72 / stt | S | 3.5000s | 0.00021389 | `c35708e34e095e7bd304997ee3c89c3088dd49d061b35db5e24e1444c8c1dbd1` |
| 73 / customer | M | 3181/1920/0/67 | 0.00080360 | `req_e14c784fe25941bf96b2ae70d1d224f4` |
| 74 / tts_customer | A | 194 ký tự | 0.00291000 | `req_cb2be03111774d75a9a48adeb859782c` |
| 75 / classifier | M | 1220/0/0/6 | 0.00049760 | `req_4b189cb67056453cb4a59365b2df5fd7` |
| 76 / query_embedding | E | 27 token | 0.00000054 | `req_7e43873281664c83a840e9bd19cf4642` |
| 77 / fact_check | F | 1591/0/1588/49 | 0.00022330 | `req_c49a7246e1144e8983eeadeb01d06f7a` |
| 78 / tts_fixture | A | 85 ký tự | 0.00127500 | `req_15c1add375c249c2b7c35eaf4b9aac2c` |
| 79 / stt | S | 5.8125s | 0.00035521 | `df0649799cd6f635f7c59c3188f8ae1a5c92f8ab7d9d1c82bf0d645806c59ad4` |
| 80 / customer | M | 3208/1920/0/49 | 0.00078560 | `req_cd365a3ba66649318b32ccb68677f90d` |
| 81 / tts_customer | A | 132 ký tự | 0.00198000 | `req_e66b6317c0db4cdcb26858058f224b57` |
| 82 / classifier | M | 1247/0/0/6 | 0.00050840 | `req_a21e499b2338489389a99cdd61eab8bc` |
| 83 / query_embedding | E | 36 token | 0.00000072 | `req_b8e52f5f189142e6a7e0ead4ee57804c` |
| 84 / fact_check | F | 1595/0/1592/49 | 0.00022380 | `req_7e5643cba40244b08b7ee7c6552546ba` |
| 85 / tts_fixture | A | 90 ký tự | 0.00135000 | `req_41cf1f4ef20b4f0aa424a4b40232675c` |
| 86 / stt | S | 5.4000s | 0.00033000 | `f7d7dfc343e6b070fa7fc27ce90dbc0c487d291634b910a1382fd937f1c09abe` |
| 87 / customer | M | 3213/0/0/44 | 0.00135560 | `req_a9af95483b854a3da807b15bc2250ad1` |
| 88 / tts_customer | A | 98 ký tự | 0.00147000 | `req_5fcfa49701544eadbff3c6f04a6113b2` |
| 89 / classifier | M | 1252/0/0/6 | 0.00051040 | `req_d169d9f3caef4c3d976ee40dc6ee5ebc` |
| 90 / query_embedding | E | 36 token | 0.00000072 | `req_44ebb1e504e04c3999d392931172ae74` |
| 91 / fact_check | F | 1597/0/1594/52 | 0.00022555 | `req_7367c04b186b4f9c91300d17ca3b7a96` |
| 92 / tts_fixture | A | 104 ký tự | 0.00156000 | `req_cac55422ca2d46be8ab6637e6ccba775` |
| 93 / stt | S | 6.7750s | 0.00041403 | `95e5111f2288f6cac847f112e3c37dd5d413c67d9e65510bd8c0dd51a37da3cd` |
| 94 / customer | M | 3207/1920/0/40 | 0.00077080 | `req_8403d9dc1b8c4f25891f48e207cc5be8` |
| 95 / tts_customer | A | 93 ký tự | 0.00139500 | `req_be3c4d02573c46a397c13a320ce18706` |
| 96 / classifier | M | 1246/0/0/6 | 0.00050800 | `req_92f2520e6d7f4c0a9b206992bd68862d` |
| 97 / query_embedding | E | 45 token | 0.00000090 | `req_401d10ffbd224235952665c0b2da95ee` |
| 98 / fact_check | F | 1606/0/1603/56 | 0.00022868 | `req_0a07349dde334bbaae27119caf843b97` |
| 99 / grader | G | 5758/0/0/505 | 0.01555600 | `req_de17ff0dd0624ab3958bef82fc902931` |

</details>
