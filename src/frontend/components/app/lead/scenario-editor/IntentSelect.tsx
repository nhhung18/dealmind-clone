import type { ScenarioEdge } from "./types";

const OBJECTION_LABELS: Record<string, string> = {
  gia_cao: "Khách cho rằng giá cao",
  kha_nang_chi_tra: "Khách lo vượt khả năng chi trả",
  tai_chinh_vay: "Khách quan tâm tài chính và vay",
  thoi_diem: "Khách muốn chờ thêm",
  phap_ly: "Khách băn khoăn về pháp lý",
  tien_do_ban_giao: "Khách băn khoăn về tiến độ bàn giao",
  san_pham_vi_tri: "Khách băn khoăn về sản phẩm hoặc vị trí",
  canh_tranh: "Khách so sánh với dự án khác",
  can_hoi_y_kien: "Khách cần hỏi ý kiến gia đình",
  khong_tin_moi_gioi: "Khách chưa tin tưởng tư vấn viên",
};

const INTENT_LABELS: Record<string, string> = {
  ...OBJECTION_LABELS,
  nhom_tai_chinh: "Nhóm mối quan tâm: tài chính",
  nhom_vi_tri_tien_ich: "Nhóm mối quan tâm: vị trí và tiện ích",
  nhom_phap_ly_tien_do: "Nhóm mối quan tâm: pháp lý và tiến độ",
  nhom_quyet_dinh: "Nhóm mối quan tâm: quyết định mua",
  tim_hieu_them: "Khách muốn tìm hiểu thêm",
  phan_hoi_moi: "Phản hồi khác của khách",
};

export function IntentSelect({ value, edges, onChange }: {
  value: string; edges: ScenarioEdge[]; onChange: (value: string) => void;
}) {
  const options = new Map(Object.entries(INTENT_LABELS));
  for (const [key, label] of Object.entries(OBJECTION_LABELS)) {
    options.set(`van_lai_${key}`, `Khách hỏi lại: ${label.replace(/^Khách /, "")}`);
  }
  for (const edge of edges) {
    if (!options.has(edge.intent)) options.set(edge.intent, edge.condition.trim() || "Tình huống đã có trong cây");
  }
  if (!options.has(value)) options.set(value, "Ý định hiện tại của nhánh");

  return <label className="block min-w-0 space-y-1.5 text-xs font-semibold text-ink2">
    <span>Ý định khách hàng</span>
    <select value={value} onChange={event => onChange(event.target.value)} aria-label="Ý định khách hàng"
      className="min-w-0 w-full max-w-full rounded-lg border border-line bg-paper px-3 py-2 text-xs font-normal text-ink focus:border-blue focus:outline-none">
      {Array.from(options, ([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select>
    <span className="block text-[11px] font-normal leading-relaxed text-muted">Chọn tình huống; mã phân loại được lưu tự động. Sửa nội dung cụ thể ở điều kiện và câu nói mẫu.</span>
  </label>;
}
