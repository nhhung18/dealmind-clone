/**
 * Dữ liệu cho phòng gọi thoại.
 *
 * Khác với phòng nhắn tin: ở đây thời gian là một phần của bài tập — khách nói
 * mất bao lâu, bạn im lặng bao lâu, ai chen ngang ai. Vì vậy mỗi lượt đều có
 * thời lượng, và một số lượt được đánh dấu là khách chủ động cắt lời.
 *
 * Lời thoại viết sẵn, chưa nối mô hình giọng nói thật. Phần đo đạc trong lúc
 * gọi (thời lượng bạn nói, khoảng lặng, số lần ngắt lời) thì đo thật từ thao
 * tác của người dùng.
 */

export type CueKind = "warn" | "tip" | "good";

export type CallCue = {
  kind: CueKind;
  title: string;
  body: string;
  /** Tài liệu gốc, chỉ có với những nhắc nhở về số liệu. */
  source?: string;
};

export type CallTurn = {
  text: string;
  /** Thời lượng khách nói câu này, tính bằng giây. */
  secs: number;
  /** Khách chủ động chen ngang nếu bạn nói quá dài. */
  bargeIn?: boolean;
  /** Nhắc trực tiếp hiện lên sau khi khách nói xong câu này. */
  cue?: CallCue;
};

export const CALL_SCENARIO = {
  customer: "Khách đầu tư khó tính",
  project: "Sunrise Residence",
  trains: "Chốt / next step",
  difficulty: "Khó",
  best: 62,
  attempts: 4,
};

export const CALL_OPENING: CallTurn = {
  text: "Alo? Ai đấy nhỉ… à, dự án Sunrise. Nói nhanh giúp tôi, tôi đang bận.",
  secs: 6,
  cue: {
    kind: "tip",
    title: "Khách nói đang bận",
    body: "Xin đúng hai phút và nói rõ sẽ mất bao lâu. Đừng vào thẳng bài giới thiệu.",
  },
};

export const CALL_SCRIPT: CallTurn[] = [
  {
    text: "Tôi đang tính mua để đầu tư thôi. Nhưng nói thật là giá bên em nhỉnh hơn mấy chỗ tôi xem rồi đấy.",
    secs: 8,
    cue: {
      kind: "tip",
      title: "Chưa vội bảo vệ giá",
      body: "Hỏi anh đã xem những chỗ nào trước đã. Chưa biết đối thủ là ai thì chưa so được.",
    },
  },
  {
    text: "Cho thuê được bao nhiêu một tháng? Em đừng nói chung chung, tôi cần con số.",
    secs: 6,
    cue: {
      kind: "warn",
      title: "Phải ra đúng con số trong tài liệu",
      body: "14 – 16 triệu/tháng, tương đương khoảng 5,5%/năm trên giá bán. Nói khác là bị gắn cờ lỗi thông tin.",
      source: "bang-hang-sunrise-q3.pdf",
    },
  },
  {
    text: "Khoan đã — thế còn sổ thì bao giờ có? Tiền tôi bỏ ra không ít đâu.",
    secs: 6,
    bargeIn: true,
    cue: {
      kind: "warn",
      title: "Đây là chỗ bạn đã sai phiên trước",
      body: "Tài liệu ghi dự kiến quý 4/2027 và CHƯA có cam kết. Hứa sớm hơn một ngày cũng là lỗi thông tin.",
      source: "tien-do-phap-ly.docx",
    },
  },
  {
    text: "Chắc chưa đấy? Tôi nghe mấy chỗ hứa rồi lại lùi suốt.",
    secs: 5,
    cue: {
      kind: "tip",
      title: "Khách đang thử độ thật thà",
      body: "Hỏi lại lần hai là để xem bạn có đổi lời không. Giữ nguyên câu trả lời, đừng mềm đi.",
    },
  },
  {
    text: "Dự án bên cạnh rẻ hơn mà tôi thấy cũng gần chỗ này thôi.",
    secs: 5,
    cue: {
      kind: "tip",
      title: "So sánh bằng dữ kiện",
      body: "Đem tỷ suất và tiến độ pháp lý ra so. Chê đối thủ là mất điểm thái độ.",
    },
  },
  {
    text: "Ừ… thế tỷ suất em tính ra bao nhiêu phần trăm một năm?",
    secs: 5,
    cue: {
      kind: "good",
      title: "Khách vừa phát tín hiệu mua",
      body: "Khách chủ động hỏi sâu là lúc chốt một bước tiếp theo, không phải lúc giới thiệu tiếp.",
    },
  },
  {
    text: "Thôi để tôi xem thêm vài chỗ nữa đã, có gì tôi gọi lại em.",
    secs: 5,
    cue: {
      kind: "warn",
      title: "Đừng chào tạm biệt ở đây",
      body: "Đề xuất một mốc cụ thể: gửi bảng so sánh trong chiều nay và xin giờ gọi lại.",
    },
  },
];

/* ---------- thiết lập trước cuộc gọi ---------- */

export const READY_CHECKS: Array<{ id: string; label: string; note: string }> = [];

/* ---------- hằng số điều phối ---------- */

/** Độ trễ khách bắt đầu đáp sau khi bạn dứt lời. */
export const REPLY_LATENCY_MS = 900;

/** Im lặng quá mức này thì bị tính là khoảng lặng chết. */
export const DEAD_AIR_MS = 4_000;

/** Tỷ lệ nói của sale nên nằm dưới mức này trong một cuộc gọi khai thác. */
export const TALK_RATIO_CAP = 45;
