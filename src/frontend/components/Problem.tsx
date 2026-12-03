const PAINS = [
  {
    what: "Sale nói sai giá, tiến độ thanh toán hoặc tình trạng pháp lý dự án",
    cost: "Khiếu nại, đòi hoàn cọc, uy tín thương hiệu tổn thất lâu dài",
    fix: "Đối chiếu từng câu trả lời với tài liệu dự án, cảnh báo ngay trong phiên",
  },
  {
    what: "Mở bán dự án mới, cả đội phải thuộc sản phẩm trong khoảng mười ngày",
    cost: "Sale ra hiện trường khi chưa nắm sản phẩm, mất khách ngay tuần đầu",
    fix: "Chứng nhận riêng cho từng dự án, đạt rồi mới được nhận lead",
  },
  {
    what: "Trưởng nhóm không thể kèm tay từng người trong đội",
    cost: "Phần lớn đội tự bơi, chất lượng tư vấn phụ thuộc may rủi",
    fix: "Bản đồ năng lực toàn đội, chỉ rõ ai đang yếu ở trục nào",
  },
  {
    what: "Sale mới ngại gọi điện, không có chỗ tập riêng tư",
    cost: "Họ học nghề bằng cách thử và sai trên chính khách hàng thật",
    fix: "Luyện với khách hàng AI bất kể giờ giấc, không ai trong nhóm nhìn thấy",
  },
];

export default function Problem() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col gap-2">
            <span className="eyebrow">Bài toán thực tế</span>
            <h2 className="font-display font-bold text-[clamp(22px,3vw,30px)] text-ink tracking-tight max-w-[500px]">
              4 vấn đề đội sale đang gặp phải
            </h2>
          </div>

          {/* compare two-col card — saasable mist pattern */}
          <div className="grid overflow-hidden rounded-[28px] md:rounded-[40px] border border-line md:grid-cols-2">
            <div className="border-b border-line bg-mist p-6 md:p-8 md:border-r md:border-b-0">
              <span className="mb-3 block font-mono text-[13px] tracking-[0.1em] uppercase text-muted">
                Phương pháp truyền thống
              </span>
              <h3 className="mb-2 text-[15px] font-bold text-ink">Thêm các buổi đào tạo kỹ năng</h3>
              <p className="text-[14px] leading-[1.6] text-ink2">
                Dạy thêm kỹ năng mềm và diễn thử trong họp nhóm, nhưng thiếu công cụ đo lường thực tế và không kiểm soát được mức độ tiếp thu của từng cá nhân.
              </p>
            </div>
            <div className="p-6 md:p-8">
              <span className="mb-3 block font-mono text-[13px] tracking-[0.1em] uppercase text-blue">
                Rủi ro thực tế
              </span>
              <h3 className="mb-2 text-[15px] font-bold text-ink">Tư vấn sai lệch thông tin dự án</h3>
              <p className="text-[14px] leading-[1.6] text-ink2">
                Phần lớn sự cố tư vấn BĐS bắt nguồn từ sai giá, tiến độ thanh toán và hồ sơ pháp lý. DealMind đặt{" "}
                <b className="font-semibold text-ink">kiểm chứng độ chính xác thông tin</b>{" "}
                ngang hàng với chấm điểm kỹ năng.
              </p>
            </div>
          </div>

          {/* table — inside mist card */}
          <div className="overflow-hidden rounded-[28px] md:rounded-[40px] bg-mist">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[620px] border-collapse text-sm">
                <thead>
                  <tr>
                    {["Điều đang xảy ra", "Doanh nghiệp mất gì", "DealMind xử lý"].map((h) => (
                      <th
                        key={h}
                        className="border-b border-line/50 bg-mist2 px-6 py-4 text-left font-mono text-[13px] font-medium tracking-[0.1em] whitespace-nowrap uppercase text-muted"
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {PAINS.map((row, i) => {
                    const b = i < PAINS.length - 1 ? "border-b border-line/30" : "";
                    return (
                      <tr key={row.what} className={i % 2 === 0 ? "" : "bg-paper/40"}>
                        <td className={`px-6 py-4 align-top leading-[1.5] text-ink ${b}`}>{row.what}</td>
                        <td className={`px-6 py-4 align-top leading-[1.5] text-muted ${b}`}>{row.cost}</td>
                        <td className={`px-6 py-4 align-top leading-[1.5] text-ink2 ${b}`}>{row.fix}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
