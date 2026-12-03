const AXES = [
  {
    n: "Trục 01",
    title: "Khai thác nhu cầu",
    body: "Đặt câu hỏi mở, xác định ngân sách, mục đích mua, thời điểm ra quyết định.",
  },
  {
    n: "Trục 02",
    title: "Xử lý phản đối",
    body: "Nhận diện phản đối thật sau lời từ chối, phản hồi có căn cứ thay vì né tránh.",
  },
  {
    n: "Trục 03",
    title: "Chốt / next step",
    body: "Đọc tín hiệu mua, đề xuất bước tiếp theo cụ thể và khả thi.",
  },
  {
    n: "Trục 04",
    title: "Thái độ tư vấn",
    body: "Giữ thế chủ động, không hứa vượt thẩm quyền, không dùng chiêu gây áp lực.",
  },
];

export default function Rubric() {
  return (
    <section className="section pb-0">
      <div className="wrap">
        <div className="mb-9.5 max-w-[70ch]">
          <span className="eyebrow text-muted">Khung đánh giá</span>
          <h2 className="mb-4 font-display text-[clamp(27px,4vw,40px)] font-extrabold">
            Bốn trục chấm, trọng số cấu hình được.
          </h2>
          <p className="max-w-[62ch] text-[18px] text-ink2">
            Rubric được chốt cùng người bán giỏi ngay từ tuần 1, mỗi mức điểm có mô tả
            riêng. Sale{" "}
            <b className="font-semibold text-ink">không được xem rubric chi tiết</b> — một
            dòng phân quyền chặn hành vi cày điểm tận gốc.
          </p>
        </div>

        <div className="mb-5.5 grid gap-3.5 min-[420px]:grid-cols-2 min-[860px]:grid-cols-4">
          {AXES.map((a) => (
            <div key={a.n} className="rounded-[20px] md:rounded-[24px] bg-mist overflow-hidden h-full p-6">
              <span className="mb-2.5 block font-mono text-[14px] tracking-[0.1em] text-blue">
                {a.n}
              </span>
              <h4 className="mb-1.5 text-[16.5px] font-bold">{a.title}</h4>
              <p className="text-[14px] leading-[1.5] text-muted">{a.body}</p>
            </div>
          ))}
        </div>

        <p className="font-mono text-[14px] leading-[1.5] text-muted">
          Rubric <b className="font-medium text-ink2">trừ điểm</b> những câu hứa vượt thẩm
          quyền, thay vì cộng điểm vì &ldquo;chốt được&rdquo;. Persona AI cũng không được
          tự sinh cam kết pháp lý để sale học theo.
        </p>
      </div>
    </section>
  );
}
