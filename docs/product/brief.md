# PROJECT BRIEF — BDSO2O-08: DealMind AI Agent

> Trợ lý AI huấn luyện & luyện tập bán hàng cho đội ngũ O2O

---

## 1. Tổng quan dự án

**DealMind AI Agent** là nền tảng huấn luyện bán hàng ứng dụng AI, được thiết kế nhằm hỗ trợ đội ngũ Sale O2O nhanh chóng nâng cao kỹ năng tư vấn, xử lý phản đối và chốt sale thông qua các tình huống mô phỏng thực tế.

Hệ thống cho phép Sale tập sự tương tác với AI Agent đóng vai khách hàng, thực hành các kịch bản bán hàng, nhận đánh giá năng lực và phản hồi cải thiện sau mỗi phiên luyện tập. Đồng thời, Sale Lead có thể theo dõi tiến độ học tập, đánh giá kết quả luyện tập và đưa ra góp ý chuyên môn để cá nhân hóa quá trình đào tạo.

**Định hướng sản phẩm:** Chuyển đổi hoạt động đào tạo sale từ phương thức truyền đạt kiến thức một chiều sang mô hình luyện tập liên tục, đánh giá dựa trên năng lực và cải thiện theo từng cá nhân.

| Hạng mục | Mô tả |
| --- | --- |
| Tên dự án | DealMind AI Agent |
| Mã đề tài | BDSO2O-08 |
| Lĩnh vực | PropTech / SalesTech / AI Agent |
| Đối tượng sử dụng | Sale tập sự, Sale Lead, Admin |
| Đối tượng đào tạo | Đội ngũ Sale O2O |
| Giải pháp cốt lõi | AI Sales Simulation & Personalized Coaching |
| Hình thức | Nền tảng web ứng dụng AI Agent |

---

## 2. Bối cảnh & vấn đề cần giải quyết

### 2.1. Bối cảnh

Trong mô hình kinh doanh O2O (Online-to-Offline), đội ngũ bán hàng đóng vai trò kết nối khách hàng trên nền tảng trực tuyến với các hoạt động tư vấn, giao dịch hoặc trải nghiệm thực tế.

Đặc biệt trong lĩnh vực bất động sản, nhân viên sale cần có khả năng khai thác nhu cầu, nắm bắt tâm lý khách hàng, tư vấn sản phẩm và xử lý các phản đối phát sinh trong quá trình bán hàng.

Tuy nhiên, với đội ngũ liên tục tuyển mới, việc duy trì chất lượng tư vấn đồng đều và đảm bảo nhân viên sẵn sàng trước khi tiếp xúc khách hàng thực tế là một thách thức.

### 2.2. Các vấn đề cốt lõi

| Vấn đề | Tác động |
| --- | --- |
| Sale mới liên tục được tuyển dụng | Tăng áp lực đào tạo và onboarding |
| Chất lượng tư vấn không đồng đều | Trải nghiệm khách hàng thiếu nhất quán |
| Thiếu môi trường luyện tập thực tế | Sale dễ lúng túng khi gặp khách hàng khó tính |
| Đánh giá năng lực chưa có hệ thống | Khó xác định chính xác điểm yếu của từng sale |
| Thiếu lộ trình đào tạo cá nhân hóa | Nhân viên có thể học nội dung không phù hợp với năng lực |
| Sale Lead khó theo sát từng cá nhân | Tốn thời gian giám sát và phản hồi thủ công |

### 2.3. Bài toán sản phẩm

> Làm thế nào để giúp một Sale tập sự có thể chủ động luyện tập với các tình huống bán hàng thực tế, biết rõ mình đang yếu ở đâu và từng bước đạt chuẩn năng lực trước khi tiếp xúc khách hàng thật, đồng thời giúp Sale Lead quản lý và nâng cao chất lượng đào tạo trên toàn đội ngũ?

---

## 3. Mục tiêu sản phẩm

DealMind hướng đến 4 mục tiêu chính:

1. **Rút ngắn thời gian onboarding:** Giúp Sale tập sự nhanh chóng nắm bắt kiến thức sản phẩm, quy trình tư vấn và kỹ năng bán hàng.
2. **Chuẩn hóa năng lực tư vấn:** Xây dựng bộ tiêu chí đánh giá thống nhất cho toàn bộ đội Sale.
3. **Cá nhân hóa đào tạo:** Đề xuất nội dung học và bài luyện tập dựa trên điểm yếu của từng nhân viên.
4. **Tăng hiệu quả quản lý đào tạo:** Cung cấp dữ liệu giúp Sale Lead theo dõi, đánh giá và hỗ trợ nhân viên dựa trên kết quả thực tế.

### Giá trị mang lại

| Đối tượng | Giá trị |
| --- | --- |
| Sale tập sự | Có môi trường luyện tập 24/7, nhận phản hồi ngay và biết cách cải thiện |
| Sale Lead | Giảm thời gian đào tạo lặp lại, theo dõi năng lực từng nhân viên |
| Admin | Quản lý nội dung đào tạo, bộ tiêu chí đánh giá và hệ thống người dùng |
| Doanh nghiệp | Chuẩn hóa chất lượng tư vấn, tăng khả năng sẵn sàng của đội sale mới |

---

## 4. Đối tượng sử dụng & phân quyền

Hệ thống có 3 role chính, mỗi role đảm nhiệm một nhóm nghiệp vụ riêng biệt.

### 4.1. Sale tập sự (Trainee)

**Mục tiêu:** Học tập, luyện tập và cải thiện kỹ năng bán hàng theo lộ trình được cá nhân hóa.

**Các chức năng chính:**

- Xem lộ trình đào tạo cá nhân.
- Truy cập tài liệu, kiến thức sản phẩm và kỹ năng bán hàng.
- Thực hành hội thoại với AI khách hàng qua Chat hoặc Mock Interview.
- Lựa chọn tình huống luyện tập theo chủ đề và độ khó.
- Nhận điểm số, nhận xét và phân tích điểm mạnh/yếu sau mỗi phiên.
- Xem lịch sử luyện tập và biểu đồ tiến bộ.
- Nhận góp ý từ Sale Lead.
- Theo dõi các kỹ năng cần cải thiện và nhiệm vụ luyện tập tiếp theo.

### 4.2. Sale Lead

**Mục tiêu:** Quản lý, giám sát và nâng cao năng lực của đội ngũ Sale tập sự.

**Các chức năng chính:**

- Xem danh sách Sale tập sự được phân công quản lý.
- Theo dõi tiến độ học tập và kết quả luyện tập của từng nhân viên.
- Xem báo cáo đánh giá năng lực AI.
- Xem lịch sử hội thoại và các tình huống Sale đã thực hành.
- Phân tích những kỹ năng Sale đang yếu hoặc chưa đạt chuẩn.
- Comment, bổ sung nhận xét chuyên môn vào báo cáo đánh giá.
- Đề xuất hoặc giao nhiệm vụ luyện tập bổ sung.
- Theo dõi mức độ cải thiện sau khi Sale hoàn thành nhiệm vụ.

### 4.3. Admin

**Mục tiêu:** Quản trị hệ thống và đảm bảo nội dung đào tạo phù hợp với nghiệp vụ bán hàng O2O.

**Các chức năng chính:**

- Quản lý tài khoản và phân quyền người dùng.
- Quản lý Sale Lead, Sale tập sự và quan hệ quản lý giữa họ.
- Quản lý bộ tài liệu kiến thức sản phẩm, chính sách và quy trình bán hàng.
- Quản lý bộ kỹ năng và rubric đánh giá.
- Tạo, chỉnh sửa và quản lý các kịch bản khách hàng mô phỏng.
- Thiết lập lộ trình đào tạo và nội dung học tập.
- Theo dõi số liệu tổng quan về hoạt động đào tạo.
- Quản lý cấu hình AI và các thiết lập liên quan.

---

## 5. Phân tích chức năng cốt lõi

DealMind không nên chỉ là một chatbot có thể trò chuyện về bán hàng. Giá trị cốt lõi cần nằm ở vòng lặp **Học tập → Thực hành → Đánh giá → Cải thiện → Thực hành lại**.

### 5.1. AI Sales Simulation — Mô phỏng khách hàng bằng AI

Đây là chức năng trung tâm của sản phẩm.

AI Agent sẽ đóng vai một khách hàng có nhu cầu, tâm lý, mức độ quan tâm và những phản đối cụ thể. Sale tập sự phải chủ động tư vấn, khai thác nhu cầu và thuyết phục khách hàng trong một cuộc hội thoại mô phỏng.

**Các chế độ luyện tập:**

| Chế độ | Mô tả |
| --- | --- |
| Guided Practice | AI gợi ý hoặc hướng dẫn Sale trong quá trình luyện tập |
| Free Practice | Sale tự do hội thoại với AI khách hàng |
| Mock Interview | AI đưa ra tình huống, Sale phản hồi như trong một buổi đánh giá năng lực |
| Challenge Mode | Sale đối mặt với khách hàng khó tính, giới hạn thời gian hoặc mục tiêu cụ thể |

**Ví dụ tình huống:**

AI đóng vai một khách hàng đang quan tâm đến căn hộ nhưng có những phản đối:

- Giá bán cao hơn ngân sách dự kiến.
- Chưa tin tưởng vào chủ đầu tư.
- Muốn tham khảo thêm các dự án khác.
- Chưa thấy lý do cần mua ngay.
- Muốn hỏi thêm ý kiến người thân trước khi quyết định.

Sale cần tự mình xử lý các phản đối này thông qua hội thoại.

> **Điểm khác biệt cần hướng tới:** AI không chỉ trả lời theo kịch bản cố định mà cần phản ứng linh hoạt theo cách tư vấn của Sale, mức độ thuyết phục và diễn biến cuộc hội thoại.

### 5.2. AI Sales Evaluation — Đánh giá năng lực Sale

Sau mỗi phiên luyện tập, AI phân tích hội thoại và đánh giá theo một bộ tiêu chí thống nhất.

**Đề xuất 5 nhóm kỹ năng đánh giá:**

| Kỹ năng | Nội dung đánh giá |
| --- | --- |
| Khai thác nhu cầu | Đặt câu hỏi, xác định nhu cầu, ngân sách, mục tiêu của khách hàng |
| Kiến thức sản phẩm | Độ chính xác của thông tin, khả năng tư vấn sản phẩm phù hợp |
| Giao tiếp & thuyết phục | Diễn đạt rõ ràng, tạo niềm tin, duy trì hội thoại |
| Xử lý phản đối | Nhận diện vấn đề, phản hồi phù hợp, giải quyết băn khoăn |
| Chốt sale / Next Step | Xác định tín hiệu mua hàng, đề xuất bước tiếp theo phù hợp |

Mỗi nhóm kỹ năng có thể được chấm theo thang điểm 100, với trọng số được Admin cấu hình.

**Đầu ra của AI Evaluation:**

- Tổng điểm phiên luyện tập.
- Điểm chi tiết theo từng kỹ năng.
- Điểm mạnh thể hiện trong hội thoại.
- Những lỗi hoặc cơ hội tư vấn bị bỏ lỡ.
- Trích dẫn các đoạn hội thoại minh họa cho nhận xét.
- Gợi ý câu trả lời hoặc cách xử lý tốt hơn.
- Đề xuất bài tập tiếp theo.

> **Lưu ý:** Điểm AI nên được xem là công cụ hỗ trợ đánh giá và huấn luyện, không phải kết luận tuyệt đối về năng lực của nhân viên. Sale Lead cần có khả năng xem lại hội thoại và bổ sung nhận xét.

### 5.3. Personalized Learning Path — Lộ trình đào tạo cá nhân hóa

Hệ thống sử dụng kết quả đánh giá từ các phiên luyện tập để đề xuất lộ trình học tập phù hợp với từng Sale.

**Ví dụ:**

Sale A có điểm khai thác nhu cầu tốt nhưng thường thất bại khi khách hàng phản đối về giá.

Hệ thống có thể:

1. Xác định kỹ năng xử lý phản đối về giá đang yếu.
2. Đề xuất tài liệu liên quan đến xử lý phản đối.
3. Giao các tình huống mô phỏng tập trung vào vấn đề giá.
4. Theo dõi kết quả các lần luyện tập tiếp theo.
5. Đánh giá mức độ cải thiện và đề xuất nội dung tiếp theo.

**Lộ trình cần có các trạng thái như:**

- Chưa bắt đầu.
- Đang học.
- Cần luyện tập thêm.
- Đạt yêu cầu.
- Hoàn thành.

Ở giai đoạn MVP, nên ưu tiên hệ thống đề xuất bài học dựa trên quy tắc và ngưỡng điểm cấu hình được, sau đó mới nâng cấp lên AI lập lộ trình linh hoạt hơn.

### 5.4. Sales Performance Dashboard — Dashboard theo dõi năng lực

Dashboard phục vụ cả Sale tập sự và Sale Lead, nhưng cần hiển thị thông tin theo mục tiêu sử dụng.

**Đối với Sale tập sự:**

- Tiến độ hoàn thành lộ trình.
- Điểm trung bình các phiên luyện tập.
- Biểu đồ cải thiện kỹ năng theo thời gian.
- Kỹ năng mạnh nhất và kỹ năng cần cải thiện.
- Các nhiệm vụ luyện tập được đề xuất.

**Đối với Sale Lead:**

- Tổng số Sale đang quản lý.
- Tiến độ đào tạo của từng Sale.
- Điểm đánh giá trung bình theo kỹ năng.
- Các Sale cần hỗ trợ thêm.
- Lịch sử luyện tập và phản hồi.
- Tình trạng hoàn thành các nhiệm vụ được giao.

### 5.5. Mentor Feedback — Góp ý từ Sale Lead

AI có thể đánh giá theo rubric, nhưng Sale Lead có kinh nghiệm thực chiến và hiểu rõ nghiệp vụ nội bộ. Vì vậy, sự kết hợp giữa AI và con người là một phần quan trọng của sản phẩm.

**Quy trình đề xuất:**

1. AI tạo báo cáo đánh giá sau phiên luyện tập.
2. Sale Lead xem lại báo cáo và hội thoại.
3. Sale Lead comment, bổ sung góc nhìn thực tế hoặc chỉnh lại nhận xét chưa phù hợp.
4. Sale tập sự nhận thông báo và xem góp ý.
5. Sale tập sự thực hiện bài luyện tập bổ sung.
6. Sale Lead theo dõi kết quả cải thiện.

Đây là cơ chế **Human-in-the-Loop**, giúp tăng chất lượng đào tạo và hạn chế việc phụ thuộc hoàn toàn vào nhận xét của AI.
