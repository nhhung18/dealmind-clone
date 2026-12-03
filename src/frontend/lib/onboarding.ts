/**
 * Hướng dẫn sử dụng chỉ vào nút thật trên trang, theo vai trò.
 *
 * Mở ra là mục lục các phần (tính năng) bấm vào được. Chọn một phần: hướng dẫn chuyển tới trang của phần đó và làm
 * sáng lần lượt từng nút/ô thật (`data-tour` trên trang) kèm khung giải thích. «Bỏ qua phần này» sang tính năng tiếp
 * theo, «Mục lục» quay lại danh sách phần, «Thoát» đóng hẳn.
 *
 * Mỗi bước có thể nêu nhiều mốc: dùng mốc đầu tiên đang hiện trên trang (trang chưa có dữ liệu thì không có bảng,
 * nên mốc sau thường là cả vùng nội dung `page-content`). Không thấy mốc nào thì khung hiện giữa màn hình.
 *
 * Chỉ tự hiện lần đầu tiên mỗi tài khoản đăng nhập trên một trình duyệt (ghi nhớ ở trình duyệt — đây chỉ là tuỳ chọn
 * hiển thị). Nút «Hướng dẫn» trên thanh trên cùng mở lại bất cứ lúc nào (sự kiện TOUR_EVENT).
 */
import type { Role } from "./roles";

export type TourStep = {
  /** Mốc `data-tour` cần làm sáng, theo thứ tự ưu tiên; bỏ trống = khung giữa màn hình. */
  target?: string[];
  title: string;
  body: string;
  /** Các thao tác, hiện dạng danh sách đánh số. */
  items?: string[];
};

export type TourSection = {
  /** Trang của phần: mở phần này thì hướng dẫn chuyển tới đây. Cũng là mốc mục menu (AppNav gắn data-tour={href}). */
  href: string;
  title: string;
  /** Một câu mô tả hiện ở mục lục. */
  summary: string;
  steps: TourStep[];
};

export const TOUR_EVENT = "dm-open-tour";
const doneKey = (role: Role, email: string) => `dm-tour-done:${role}:${email.toLowerCase()}`;
const seenKey = (role: Role, email: string) => `dm-tour-seen:${role}:${email.toLowerCase()}`;

/** Lời mở đầu ở mục lục theo vai trò. */
export const TOUR_INTRO: Record<Role, { title: string; body: string }> = {
  trainee: {
    title: "Làm quen với DealMind",
    body: "Luyện tư vấn với khách hàng AI trước khi gặp khách thật, rồi xem điểm và chỗ nói sai thông tin. Chọn một phần để xem hướng dẫn ngay trên trang thật.",
  },
  lead: {
    title: "DealMind cho trưởng nhóm",
    body: "Theo dõi nhóm luyện tập, duyệt điểm, góp ý và giao bài đúng điểm yếu. Chọn một phần để xem hướng dẫn ngay trên trang thật.",
  },
  company_admin: {
    title: "Thiết lập DealMind cho công ty",
    body: "Tài khoản, đội nhóm, tài liệu và cách chấm điểm. Chọn một phần để xem hướng dẫn ngay trên trang thật.",
  },
  admin: { title: "", body: "" },
};

/** Bước đầu của mỗi phần: làm sáng mục menu (màn hình nhỏ không có menu thì làm sáng tiêu đề trang). */
const menu = (href: string, title: string, body: string): TourStep => ({ target: [href, "page-title"], title, body });

export const TOURS: Record<Role, TourSection[]> = {
  trainee: [
    {
      href: "/trainee/phong-luyen",
      title: "Phòng luyện tập",
      summary: "Luyện với khách hàng AI bằng nhắn tin hoặc gọi thoại.",
      steps: [
        menu("/trainee/phong-luyen", "Mở Phòng luyện tập", "Mục này trên menu đưa bạn tới nơi luyện chính. Mọi phiên luyện đều bắt đầu từ đây."),
        { target: ["practice-project"], title: "Chọn dự án", body: "Chọn dự án bạn đang bán. Bài luyện và chân dung khách sẽ lọc theo dự án này." },
        {
          target: ["practice-training", "practice-project"],
          title: "Chọn bài luyện",
          body: "Bài trưởng nhóm giao (kèm số phiên và hạn) nằm ở nhóm «Lead giao cho bạn»; nhóm «Luyện tự do» để tự chọn kịch bản. Dòng chữ bên dưới cho biết bài có tài liệu hỗ trợ (tờ phao) hay không.",
        },
        {
          target: ["practice-persona"],
          title: "Chọn chân dung khách",
          body: "Mỗi chân dung là một kiểu khách với tính cách, mối quan tâm và độ khó riêng. Mới bắt đầu nên chọn khách dễ.",
        },
        {
          target: ["practice-mode"],
          title: "Chọn chế độ luyện tập",
          body: "Hai chế độ:",
          items: [
            "«Có trợ giúp»: có gợi ý khi bí, phiên được nhận xét nhưng không tính vào chứng nhận.",
            "«Tự lực»: không gợi ý, được chấm chính thức và tính vào chứng nhận.",
          ],
        },
        {
          target: ["practice-start"],
          title: "Bắt đầu luyện tập",
          body: "Bấm «Bắt đầu luyện tập» rồi chọn hình thức:",
          items: [
            "«Nhắn tin»: bấm «Bắt đầu phiên» ở thanh phía trên rồi trò chuyện; xong bấm «Kết thúc phiên».",
            "«Gọi thoại»: tích đồng ý ghi âm, bấm «Bật micro», chọn «Gọi thường» hoặc «Gọi video»; giữ phím cách khi nói, thả ra để khách trả lời.",
            "Khi gọi, nếu có tài liệu hỗ trợ thì bấm «Tờ phao» để xem số liệu cần nhớ.",
            "Kết thúc phiên, hệ thống đối chiếu tài liệu và chấm điểm — xem kết quả ở «Phân tích».",
          ],
        },
      ],
    },
    {
      href: "/trainee/lo-trinh",
      title: "Lộ trình huấn luyện",
      summary: "Các chặng kỹ năng đi theo thứ tự, chặng sau mở khi xong chặng trước.",
      steps: [
        menu("/trainee/lo-trinh", "Mở Lộ trình huấn luyện", "Các chặng kỹ năng theo thứ tự công ty đặt ra cho sale."),
        {
          target: ["path-progress", "page-content"],
          title: "Tiến độ của bạn",
          body: "Số chặng đã xong, chặng đang học, số bài học còn lại và số phiên đạt cần có ở chặng hiện tại (kèm điểm tối thiểu).",
        },
        {
          target: ["path-stages", "page-content"],
          title: "Từng chặng",
          body: "Mỗi chặng có bài học (tài liệu cần đọc) và kịch bản luyện. Xong bài học và đủ phiên đạt điểm tối thiểu thì chặng sau mở khoá.",
        },
      ],
    },
    {
      href: "/trainee/tai-lieu",
      title: "Tài liệu sản phẩm",
      summary: "Bảng giá, chính sách, pháp lý… — nguồn để trả lời khách cho đúng.",
      steps: [
        menu("/trainee/tai-lieu", "Mở Tài liệu sản phẩm", "Tài liệu của từng dự án — cũng là nguồn hệ thống dùng để kiểm chứng lời bạn nói khi luyện."),
        {
          target: ["docs-filters", "page-content"],
          title: "Tìm và lọc",
          body: "Tìm theo tên hoặc nội dung, chọn dự án và loại tài liệu (bảng giá, chính sách, pháp lý…).",
        },
        {
          target: ["docs-list", "page-content"],
          title: "Đọc tài liệu",
          body: "Cách đọc:",
          items: [
            "Tài liệu có nhãn «Bắt buộc» cần đọc để đủ điều kiện chứng nhận dự án; tài liệu bắt buộc chưa đọc có viền nổi bật.",
            "Mở tài liệu để đọc, xong bấm «Đánh dấu đã đọc».",
          ],
        },
      ],
    },
    {
      href: "/trainee/tien-bo",
      title: "Lịch sử phiên",
      summary: "Mọi phiên bạn đã luyện kèm điểm số.",
      steps: [
        menu("/trainee/tien-bo", "Mở Lịch sử phiên", "Danh sách các phiên bạn đã luyện."),
        {
          target: ["page-content"],
          title: "Danh sách phiên",
          body: "Mỗi dòng là một phiên: thời gian bắt đầu, kiểu khách và điểm /100. Bấm vào phiên để mở báo cáo chi tiết.",
        },
      ],
    },
    {
      href: "/trainee/bao-cao",
      title: "Phân tích",
      summary: "Báo cáo từng phiên: điểm theo tiêu chí, câu nói sai thông tin, cách nói tốt hơn.",
      steps: [
        menu("/trainee/bao-cao", "Mở Phân tích", "Báo cáo chi tiết của phiên gần nhất; chọn phiên khác ở danh sách trên trang."),
        {
          target: ["report-axes", "page-content"],
          title: "Tiêu chí đánh giá và gợi ý",
          body: "Điểm từng kỹ năng của phiên. Bên dưới là các câu trích dẫn kèm «Thử nói thế này» — cách nói tốt hơn — và mục «Làm gì tiếp».",
        },
        {
          target: ["report-transcript", "page-content"],
          title: "Transcript",
          body: "Toàn bộ hội thoại của phiên (cuộc gọi có thêm bản ghi âm). Câu nói sai thông tin được cảnh báo kèm trích dẫn tài liệu.",
        },
        {
          target: ["report-appeal", "page-content"],
          title: "Khiếu nại điểm",
          body: "Thấy điểm chưa đúng, viết lý do rồi bấm «Gửi khiếu nại» — trưởng nhóm sẽ xem lại phiên.",
        },
      ],
    },
    {
      href: "/trainee/gop-y",
      title: "Góp ý của trưởng nhóm",
      summary: "Nhận xét và điểm được trưởng nhóm chỉnh.",
      steps: [
        menu("/trainee/gop-y", "Mở Góp ý của trưởng nhóm", "Nơi nhận nhận xét của trưởng nhóm sau khi họ xem phiên của bạn."),
        {
          target: ["page-content"],
          title: "Hộp góp ý",
          body: "Mỗi góp ý ghi người gửi, phiên liên quan và điểm được chỉnh kèm lý do (nếu có).",
        },
      ],
    },
    {
      href: "/trainee/chung-nhan",
      title: "Chứng nhận dự án",
      summary: "Bạn đã đủ điều kiện với từng dự án đang mở bán chưa.",
      steps: [
        menu("/trainee/chung-nhan", "Mở Chứng nhận dự án", "Trạng thái đạt hay chưa đạt cho từng dự án đang mở bán."),
        { target: ["cert-summary", "page-content"], title: "Tổng quan", body: "Số dự án bạn đã đạt và tiến độ chung." },
        {
          target: ["cert-projects", "page-content"],
          title: "Điều kiện từng dự án",
          body: "Mỗi dự án cần đủ:",
          items: [
            "Đủ số phiên «Tự lực» với điểm trung bình đạt ngưỡng.",
            "«Không còn lỗi thông tin» trong các phiên gần nhất.",
            "«Có phiên được trưởng nhóm duyệt».",
            "Đã đọc đủ tài liệu bắt buộc. Chưa đạt thì bấm «Luyện thêm».",
          ],
        },
      ],
    },
  ],

  lead: [
    {
      href: "/lead",
      title: "Bảng điều khiển đội",
      summary: "Tình hình chung của nhóm và việc đang chờ bạn.",
      steps: [
        menu("/lead", "Mở Bảng điều khiển đội", "Nên xem đầu tiên mỗi ngày."),
        {
          target: ["lead-stats", "page-content"],
          title: "Số liệu tuần này",
          body: "Số phiên chờ bạn duyệt, nhân sự bạn quản lý, số người đạt chứng nhận và điểm trung bình đội.",
        },
        {
          target: ["lead-work", "page-content"],
          title: "Việc cần làm và năng lực đội",
          body: "Hàng đợi duyệt, điểm gần đây của từng thành viên và điểm trung bình đội theo từng trục.",
        },
      ],
    },
    {
      href: "/lead/du-an",
      title: "Dự án",
      summary: "Tài liệu của từng dự án — nguồn kiểm chứng và dựng kịch bản.",
      steps: [
        menu("/lead/du-an", "Mở Dự án", "Các dự án nhóm bạn phụ trách."),
        { target: ["lead-projects-add", "page-content"], title: "Thêm dự án", body: "Bấm «+ Thêm dự án mới» để tạo dự án cho nhóm (mã, tên, trạng thái)." },
        {
          target: ["lead-projects-list", "page-content"],
          title: "Nạp tài liệu cho dự án",
          body: "Bấm vào một dự án, mở tab «Tài liệu»:",
          items: [
            "Chọn file PDF có chữ, TXT hoặc Markdown (tối đa 10 MB); hệ thống gợi ý loại tài liệu, bạn đổi được.",
            "Kiểm tra nội dung trích xuất, đặt ngày hiệu lực rồi «Lưu và xử lý tài liệu».",
            "Hệ thống báo loại tài liệu còn thiếu theo loại sản phẩm (sửa ở «Loại sản phẩm của dự án»).",
            "Chọn tài liệu đã xử lý rồi «Sinh cây từ … tài liệu đã chọn» để dựng kịch bản.",
          ],
        },
      ],
    },
    {
      href: "/lead/hang-doi",
      title: "Thẩm định luyện tập",
      summary: "Duyệt các phiên sát ngưỡng, bị khiếu nại hoặc chọn ngẫu nhiên.",
      steps: [
        menu("/lead/hang-doi", "Mở Thẩm định luyện tập", "Hàng chờ các phiên cần bạn xem trước khi điểm được chốt."),
        {
          target: ["queue-stats", "page-content"],
          title: "Tình hình hàng chờ",
          body: "Phiên chờ duyệt, phiên quá hạn (điểm tạm sắp tự chốt — xử lý trước), khiếu nại và số phiên bạn đã duyệt 7 ngày qua.",
        },
        {
          target: ["queue-filters", "page-content"],
          title: "Tìm và lọc",
          body: "Tìm theo tên sale, kịch bản hoặc mã phiên; lọc theo lý do như «Cần duyệt gấp», «Có khiếu nại», «Sát ngưỡng», «Mẫu ngẫu nhiên».",
        },
        {
          target: ["queue-list", "page-content"],
          title: "Duyệt một phiên",
          body: "Mở phiên để xem hội thoại và điểm máy chấm, rồi:",
          items: [
            "Đồng ý: bấm «Duyệt điểm này».",
            "Chưa sát: sửa điểm, ghi «Lý do sửa điểm» rồi «Chốt điểm».",
          ],
        },
      ],
    },
    {
      href: "/lead/gop-y",
      title: "Góp ý & chỉnh điểm",
      summary: "Gửi nhận xét cho sale, xem lại các lần sửa điểm.",
      steps: [
        menu("/lead/gop-y", "Mở Góp ý & chỉnh điểm", "Những gì bạn đã viết cho nhân viên và các điểm bạn đã sửa."),
        {
          target: ["page-actions"],
          title: "Viết góp ý mới",
          body: "Bấm «Viết góp ý mới»:",
          items: [
            "Chọn người nhận ở «Gửi cho».",
            "Gắn với một phiên ở «Về phiên» (không bắt buộc), viết nội dung rồi «Gửi góp ý».",
          ],
        },
        {
          target: ["page-content"],
          title: "Theo dõi",
          body: "Số góp ý 30 ngày, số điểm đã sửa, góp ý nhân viên «Chưa đọc» và lịch sử góp ý bên dưới.",
        },
      ],
    },
    {
      href: "/lead/nhan-su",
      title: "Nhân sự & năng lực",
      summary: "Ai đang luyện đều, ai cần kèm thêm.",
      steps: [
        menu("/lead/nhan-su", "Mở Danh sách nhân sự", "Từng người trong nhóm và trạng thái luyện tập."),
        {
          target: ["people-filters", "page-content"],
          title: "Tìm người cần để ý",
          body: "Tìm theo tên hoặc email; lọc «Cần để ý» để thấy người dưới ngưỡng hoặc đã ngưng luyện.",
        },
        {
          target: ["people-table", "page-content"],
          title: "Bảng nhân sự",
          body: "Phiên/tuần, trục yếu nhất, lỗi thông tin, chứng nhận và trạng thái của từng người.",
        },
        {
          target: ["/lead/nang-luc", "page-content"],
          title: "Bản đồ năng lực",
          body: "Mục ngay dưới trên menu: điểm bốn trục của từng người và cả nhóm — để biết ai yếu kỹ năng nào trước khi giao bài.",
        },
      ],
    },
    {
      href: "/lead/giao-bai",
      title: "Giao bài luyện",
      summary: "Giao kịch bản đúng điểm yếu, theo dõi tiến độ.",
      steps: [
        menu("/lead/giao-bai", "Mở Giao bài luyện", "Giao đúng kịch bản cho đúng người dựa trên trục họ đang yếu."),
        {
          target: ["page-actions"],
          title: "Giao bài mới",
          body: "Bấm «Giao bài mới»:",
          items: [
            "Chọn nhân sự và «Kịch bản».",
            "Đặt «Số phiên cần luyện» và «Hạn hoàn thành».",
            "Ghi «Vì sao giao» để sale hiểu mục tiêu.",
          ],
        },
        {
          target: ["assign-list", "page-content"],
          title: "Bài đang giao",
          body: "Tiến độ từng bài; bài đã qua hạn mà chưa đủ phiên được đánh dấu «Quá hạn».",
        },
      ],
    },
    {
      href: "/lead/kich-ban",
      title: "Kịch bản của nhóm",
      summary: "Dựng kịch bản từ tài liệu, bật/tắt tờ phao.",
      steps: [
        menu("/lead/kich-ban", "Mở Kịch bản của nhóm", "Các kịch bản nhóm bạn dùng để luyện và giao bài."),
        {
          target: ["page-actions"],
          title: "Dựng kịch bản mới",
          body: "Mở xưởng kịch bản: chọn tài liệu dự án, hệ thống sinh cây hội thoại. Bản mới phải được duyệt trước khi sale luyện.",
        },
        {
          target: ["scenarios-support", "page-content"],
          title: "Tài liệu hỗ trợ theo dự án",
          body: "Bật/tắt tờ phao trước cuộc gọi cho sale nhóm bạn theo từng dự án. Từng kịch bản có thể ghi đè trong «Sửa kịch bản».",
        },
        {
          target: ["scenarios-list", "page-content"],
          title: "Danh sách kịch bản",
          body: "Với mỗi kịch bản:",
          items: [
            "«Sửa kịch bản»: đổi tên, «Phạm vi» và tài liệu hỗ trợ.",
            "«Lưu trữ» kịch bản không dùng nữa; «Khôi phục» khi cần.",
          ],
        },
      ],
    },
    {
      href: "/lead/chung-nhan",
      title: "Tiến độ chứng nhận",
      summary: "Ai đã đủ điều kiện với dự án nào, ai còn thiếu.",
      steps: [
        menu("/lead/chung-nhan", "Mở Tiến độ chứng nhận", "Ai đã đủ điều kiện nhận khách của dự án, ai còn thiếu gì."),
        { target: ["lead-cert-conditions", "page-content"], title: "Điều kiện đạt chứng nhận", body: "Cả bốn điều kiện phải cùng đạt thì mới cấp được." },
        {
          target: ["page-content"],
          title: "Từng nhân sự",
          body: "Ai đã đạt dự án nào, ai còn thiếu điều kiện nào. Khi cần, bạn có thể «Thu hồi» chứng nhận.",
        },
      ],
    },
  ],

  company_admin: [
    {
      href: "/cong-ty/nguoi-dung",
      title: "Tài khoản & phân quyền",
      summary: "Cấp tài khoản cho trưởng nhóm và sale.",
      steps: [
        menu("/cong-ty/nguoi-dung", "Mở Tài khoản & phân quyền", "Người dùng không tự đăng ký được — bạn cấp tài khoản ở đây."),
        {
          target: ["page-actions"],
          title: "Thêm người dùng",
          body: "Bấm «Thêm người dùng», nhập họ tên, email và vai trò: Sale tập sự, Trưởng nhóm hoặc Quản trị công ty.",
        },
        { target: ["users-filters", "page-content"], title: "Tìm và lọc", body: "Tìm theo tên, email hoặc nhóm; lọc theo vai trò." },
        {
          target: ["users-table", "page-content"],
          title: "Danh sách tài khoản",
          body: "Nhóm và lần dùng gần nhất của từng người; «Khoá tài khoản» khi nhân viên nghỉ, «Mở khoá» khi cần dùng lại.",
        },
      ],
    },
    {
      href: "/cong-ty/doi-nhom",
      title: "Cơ cấu đội nhóm",
      summary: "Nối sale với trưởng nhóm và dự án.",
      steps: [
        menu("/cong-ty/doi-nhom", "Mở Cơ cấu đội nhóm", "Mỗi nhóm một trưởng nhóm duyệt phiên cho sale trong nhóm."),
        { target: ["page-actions"], title: "Tạo nhóm", body: "Bấm «Tạo nhóm», đặt «Tên nhóm» và chọn trưởng nhóm." },
        {
          target: ["teams-list", "page-content"],
          title: "Người và dự án của nhóm",
          body: "Trong từng nhóm:",
          items: [
            "«Thêm người vào nhóm» cho sale — sale chưa gán nhóm thì phiên luyện không ai duyệt.",
            "Tích các dự án của nhóm để sale trong nhóm luyện được dự án đó.",
          ],
        },
      ],
    },
    {
      href: "/cong-ty/du-an",
      title: "Dự án",
      summary: "Danh mục dự án và độ phủ tài liệu.",
      steps: [
        menu("/cong-ty/du-an", "Mở Dự án", "Mỗi dự án là một kho tri thức riêng."),
        { target: ["page-actions"], title: "Thêm dự án", body: "Bấm «Thêm dự án»: mã dự án, tên và trạng thái." },
        {
          target: ["admin-projects-list", "page-content"],
          title: "Độ phủ tài liệu",
          body: "Mỗi thẻ cho biết loại sản phẩm, số loại tài liệu bắt buộc đã có và loại còn thiếu. Thiếu loại nào thì lời sale về phần đó không được kiểm chứng.",
        },
      ],
    },
    {
      href: "/cong-ty/tai-lieu",
      title: "Kho tài liệu",
      summary: "Nạp và quản lý tài liệu của mọi dự án.",
      steps: [
        menu("/cong-ty/tai-lieu", "Mở Kho tài liệu", "Nguồn sự thật để hệ thống đối chiếu câu trả lời của sale."),
        {
          target: ["page-actions"],
          title: "Tải tài liệu lên",
          body: "Bấm «Tải tài liệu lên»: chọn dự án, file và loại tài liệu, kiểm tra nội dung rồi lưu. Tài liệu được xử lý nền trước khi dùng.",
        },
        { target: ["admin-docs-filters", "page-content"], title: "Tìm và lọc", body: "Tìm theo tiêu đề, file hoặc loại; lọc theo dự án." },
        {
          target: ["admin-docs-table", "page-content"],
          title: "Quản lý tài liệu",
          body: "Bấm «Sửa» để đổi loại tài liệu, đánh dấu «Bắt buộc đọc» (tính vào chứng nhận của sale) hoặc xoá.",
        },
      ],
    },
    {
      href: "/cong-ty/kich-ban",
      title: "Kịch bản & chân dung khách",
      summary: "Tạo các kiểu khách hàng AI để sale luyện.",
      steps: [
        menu("/cong-ty/kich-ban", "Mở Kịch bản & chân dung khách", "Sale gặp kiểu khách nào, khó tới đâu, phản đối gì."),
        {
          target: ["page-actions"],
          title: "Tạo chân dung",
          body: "Bấm «Tạo chân dung»:",
          items: [
            "Đặt «Tên chân dung», «Mô tả cho sale» và độ khó.",
            "«Mục tiêu ẩn»: điều khách thật sự cần — sale không thấy.",
            "Gắn với một dự án hoặc «Mọi dự án».",
          ],
        },
        {
          target: ["personas-list", "page-content"],
          title: "Các chân dung",
          body: "Mỗi thẻ cho biết độ khó, dự án, số phiên đã chạy; sửa hoặc tắt khi không muốn sale chọn.",
        },
      ],
    },
    {
      href: "/cong-ty/khung-danh-gia",
      title: "Khung đánh giá",
      summary: "Các tiêu chí chấm, trọng số và ngưỡng đạt.",
      steps: [
        menu("/cong-ty/khung-danh-gia", "Mở Khung đánh giá", "Cách hệ thống chấm điểm phiên luyện."),
        {
          target: ["page-actions"],
          title: "Chỉnh rubric đang dùng",
          body: "Bấm «Chỉnh rubric đang dùng»: sửa tiêu chí, mức điểm, «Trọng số %» và «Ngưỡng đạt», rồi «Lưu bản nháp mới». Xem lại bản nháp trước khi áp dụng.",
        },
        { target: ["page-content"], title: "Khung đang dùng", body: "Các trục, mức điểm đang áp dụng và lịch sử phiên bản." },
      ],
    },
    {
      href: "/cong-ty/lo-trinh",
      title: "Lộ trình huấn luyện",
      summary: "Các chặng và bài học sale đi qua theo thứ tự.",
      steps: [
        menu("/cong-ty/lo-trinh", "Mở Lộ trình huấn luyện", "Thay đổi áp dụng ngay cho mọi sale trong công ty."),
        {
          target: ["page-actions"],
          title: "Thêm chặng",
          body: "Bấm «Thêm chặng»: mã chặng, tên, mục tiêu, «Kịch bản luyện» và «Số phiên đạt cần có».",
        },
        {
          target: ["admin-path-stages", "page-content"],
          title: "Bài học trong chặng",
          body: "Trong từng chặng, «Thêm bài học» kèm «Tài liệu cần đọc»; sửa hoặc xoá chặng khi cần.",
        },
      ],
    },
    {
      href: "/cong-ty/cau-hinh",
      title: "Vận hành",
      summary: "Chất lượng chấm điểm, nhật ký và cấu hình chung.",
      steps: [
        {
          target: ["/cong-ty/chat-luong", "page-title"],
          title: "Chất lượng chấm điểm",
          body: "Độ khớp giữa điểm hệ thống và điểm trưởng nhóm đã duyệt — xem để biết máy chấm có sát không.",
        },
        {
          target: ["/cong-ty/nhat-ky", "page-title"],
          title: "Nhật ký hệ thống",
          body: "Lịch sử thao tác trên điểm số, dùng khi cần đối chiếu khiếu nại.",
        },
        menu("/cong-ty/cau-hinh", "Cấu hình chung", "Giới hạn thời lượng phiên, ngưỡng cảnh báo và thiết lập vận hành."),
        { target: ["page-content"], title: "Các thiết lập", body: "Sửa giá trị rồi bấm «Lưu cấu hình» để áp dụng cho toàn công ty." },
      ],
    },
    {
      href: "/cong-ty/goi-dich-vu",
      title: "Gói dịch vụ",
      summary: "Đăng ký gói, thanh toán, xem hạn mức.",
      steps: [
        menu("/cong-ty/goi-dich-vu", "Mở Gói dịch vụ", "Mục cuối menu."),
        { target: ["page-content"], title: "Gói và hạn mức", body: "Gói đang dùng, hạn mức còn lại; chọn gói để đăng ký hoặc nâng cấp và thanh toán." },
      ],
    },
  ],

  // Đội vận hành nền tảng là người nội bộ: không tự hiện hướng dẫn
  admin: [],
};

function store(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** Lần đầu tài khoản này mở web trên trình duyệt này thì tự hiện (và ghi nhớ để lần sau không hiện nữa). */
export function claimAutoTour(role: Role, email: string): boolean {
  if (!TOURS[role].length) return false;
  try {
    const local = store();
    if (!local || local.getItem(doneKey(role, email)) === "1") return false;
    local.setItem(doneKey(role, email), "1");
    return true;
  } catch {
    return false; // trình duyệt chặn lưu trữ: không tự hiện để khỏi hiện lại mỗi lần tải trang
  }
}

/** Các phần (theo href) người dùng đã xem hết trên trình duyệt này — để đánh dấu ✓ ở mục lục. */
export function seenSections(role: Role, email: string): string[] {
  try {
    const raw = JSON.parse(store()?.getItem(seenKey(role, email)) ?? "[]");
    return Array.isArray(raw) ? raw.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

export function markSectionSeen(role: Role, email: string, href: string): string[] {
  const next = Array.from(new Set([...seenSections(role, email), href]));
  try { store()?.setItem(seenKey(role, email), JSON.stringify(next)); } catch { /* chỉ là tuỳ chọn hiển thị */ }
  return next;
}

export function openTour(): void {
  window.dispatchEvent(new CustomEvent(TOUR_EVENT));
}
