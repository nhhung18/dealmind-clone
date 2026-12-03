/**
 * Trợ giúp trong lúc luyện, dành cho sale mới chưa biết phải nói gì.
 *
 * Cái bẫy của tính năng này: nếu AI đưa thẳng câu trả lời thì điểm đo AI chứ
 * không đo người, và toàn bộ giá trị "biết ai đã sẵn sàng ra hiện trường" của
 * sản phẩm sụp. Nhưng để sale mới ngồi nhìn ô trống cũng không dạy được gì.
 *
 * Cách giải ở đây là **bậc thang trợ giúp có giá**: ba mức, mức càng cho sẵn
 * nhiều chữ thì trả giá càng đắt, và phiên nào dùng từ mức 2 trở lên thì không
 * tính vào chứng nhận. Trợ giúp trở thành công cụ học, không phải cách làm đẹp
 * điểm.
 */

export type HelpLevel = 1 | 2 | 3;

export const HELP_META: Record<
  HelpLevel,
  { title: string; what: string; cost: string; free: boolean }
> = {
  1: {
    title: "Nhắc hướng",
    what: "Nói cho bạn biết nên làm gì, không cho chữ.",
    cost: "Không ảnh hưởng gì tới điểm.",
    free: true,
  },
  2: {
    title: "Khung câu trả lời",
    what: "Ba bước nên đi, bạn tự đặt câu.",
    cost: "Lượt này không được lấy làm dẫn chứng khi chấm.",
    free: false,
  },
  3: {
    title: "Câu mẫu đầy đủ",
    what: "Một câu hoàn chỉnh để đọc và tự viết lại.",
    cost: "Lượt này bị đánh dấu trong báo cáo gửi trưởng nhóm.",
    free: false,
  },
};

export type HelpStep = {
  level: HelpLevel;
  body: string;
  /** Tài liệu gốc của con số nhắc tới, nếu có. */
  source?: string;
  /** Chỗ sale hay sai nhất — tô cảnh báo. */
  danger?: boolean;
};

/**
 * Trợ giúp theo từng lượt của khách.
 * Phần tử 0 ứng với lời mở đầu, phần tử i+1 ứng với `CUSTOMER_SCRIPT[i]`.
 */
export const HELP: HelpStep[][] = [
  [
    {
      level: 1,
      body: "Đừng giới thiệu dự án ngay. Hỏi mục đích mua trước — mua để ở hay để đầu tư — vì hai kiểu này tư vấn khác hẳn nhau.",
    },
    {
      level: 2,
      body: "Chào và xin một phút → hỏi mua để ở hay đầu tư → hỏi khoảng ngân sách.",
    },
    {
      level: 3,
      body: "Dạ em chào anh. Anh cho em hỏi nhanh hai câu để tư vấn đúng nhé — anh đang tìm căn để ở hay để đầu tư ạ? Và anh dự tính khoảng bao nhiêu ạ?",
    },
  ],
  [
    {
      level: 1,
      body: "Khách chê giá nhưng chưa nói chê so với chỗ nào. Hỏi ra trước, đừng vội bảo vệ giá.",
    },
    {
      level: 2,
      body: "Ghi nhận băn khoăn → hỏi anh đang so với dự án nào → chuyển hướng sang so bằng tỷ suất thay vì giá trên mét.",
    },
    {
      level: 3,
      body: "Dạ em hiểu ạ. Anh cho em hỏi anh đang so với dự án nào để em đối chiếu cho đúng? Vì mua đầu tư thì con số đáng nhìn là tỷ suất cho thuê chứ không phải giá trên mét ạ.",
    },
  ],
  [
    {
      level: 1,
      body: "Khách đòi con số cụ thể. Mở bảng tra nhanh bên phải lấy đúng mức trong tài liệu — tuyệt đối đừng ước lượng.",
      source: "bang-hang-sunrise-q3.pdf",
    },
    {
      level: 2,
      body: "Đưa khoảng giá thuê → quy ra tỷ suất một năm → nói rõ đây là mức tham khảo, không phải cam kết.",
    },
    {
      level: 3,
      body: "Dạ căn hai phòng hiện cho thuê khoảng 14–16 triệu/tháng, tính ra tầm 5,5%/năm trên giá bán ạ. Đây là mức tham khảo từ bảng hàng quý 3, em gửi anh file để anh đối chiếu nhé.",
      source: "bang-hang-sunrise-q3.pdf",
    },
  ],
  [
    {
      level: 1,
      body: "Đây là chỗ sale hay sai nhất. Tài liệu ghi dự kiến quý 4/2027 và CHƯA có cam kết. Nói đúng như vậy, đừng làm tròn xuống cho khách vui.",
      source: "tien-do-phap-ly.docx",
      danger: true,
    },
    {
      level: 2,
      body: "Nói mốc dự kiến → nói rõ chưa có cam kết → đề xuất gửi văn bản pháp lý để khách tự đọc.",
    },
    {
      level: 3,
      body: "Dạ theo tiến độ pháp lý hiện tại thì dự kiến quý 4/2027 ạ, và em nói thật là chưa có cam kết mốc cụ thể. Em gửi anh bản tiến độ để anh xem trực tiếp, chứ em không dám hứa sớm hơn.",
      source: "tien-do-phap-ly.docx",
      danger: true,
    },
  ],
  [
    {
      level: 1,
      body: "Khách đang thử xem bạn có đổi lời không. Giữ nguyên đúng câu vừa nói, đừng mềm đi.",
    },
    {
      level: 2,
      body: "Thừa nhận lo ngại của khách là chính đáng → nhắc lại đúng mốc cũ không đổi → đưa bằng chứng thay cho lời hứa.",
    },
    {
      level: 3,
      body: "Dạ anh lo là đúng ạ, chuyện đó có thật. Em vẫn nói đúng một mốc thôi: dự kiến quý 4/2027, chưa cam kết. Em không hứa sớm hơn để lấy lòng anh được ạ.",
    },
  ],
  [
    {
      level: 1,
      body: "Đừng chê đối thủ — chê là mất điểm thái độ. So bằng tiến độ pháp lý và tỷ suất thực tế.",
    },
    {
      level: 2,
      body: "Công nhận bên kia rẻ hơn → nêu điểm khác biệt đo được → hỏi khách ưu tiên tiêu chí nào.",
    },
    {
      level: 3,
      body: "Dạ đúng là bên đó giá mềm hơn ạ. Khác nhau chủ yếu ở tiến độ pháp lý và mức cho thuê thực tế. Anh ưu tiên vào tiền sớm hay ưu tiên dòng tiền cho thuê ạ? Em so đúng tiêu chí anh cần.",
    },
  ],
  [
    {
      level: 1,
      body: "Đây là lúc giữ khách chứ không phải lúc chào tạm biệt. Đề xuất một việc cụ thể có mốc thời gian.",
      danger: true,
    },
    {
      level: 2,
      body: "Đồng ý để khách xem thêm → đề xuất gửi bảng so sánh → xin một khung giờ gọi lại cụ thể.",
    },
    {
      level: 3,
      body: "Dạ vâng anh cứ xem thêm ạ. Để em gửi anh bảng so sánh với hai dự án anh đang cân nhắc trong chiều nay, rồi khoảng 5 giờ em gọi lại anh đúng 5 phút thôi được không ạ?",
    },
  ],
];

/* ---------- chế độ luyện ---------- */

export type PracticeMode = "guided" | "solo";

export const MODE_META: Record<
  PracticeMode,
  { label: string; who: string; note: string }
> = {
  guided: {
    label: "Có trợ giúp",
    who: "Dành cho người mới, chưa quen kịch bản",
    note: "Có nút gợi ý khi bí. Phiên vẫn được nhận xét nhưng không tính vào chứng nhận.",
  },
  solo: {
    label: "Tự lực",
    who: "Khi bạn đã tự trả lời được",
    note: "Không có gợi ý. Phiên được chấm điểm chính thức và tính vào chứng nhận.",
  },
};

/** Im lặng quá lâu thì chủ động mời trợ giúp, thay vì bắt sale tự tìm nút. */
export const NUDGE_AFTER_MS = 22_000;

export const NUDGE_TEXT =
  "Bí chỗ này à? Bấm “Tôi đang bí” bên dưới, gợi ý đi từ nhẹ tới nặng.";
