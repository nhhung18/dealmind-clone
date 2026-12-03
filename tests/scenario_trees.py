"""Hai cây nhỏ dựng tay để kiểm hình dáng: RỘNG–NÔNG (lỗi cần bắt) và HẸP–SÂU (đúng thiết kế giai đoạn)."""

from src.scenario.schema import Claim, ClaimCategory, Edge, Node, NodeKind, ScenarioTree, Tone, ToneSpec

CLAIMS = [
    Claim(id="C001", text="Đơn giá từ 52 triệu đồng mỗi mét vuông.", category=ClaimCategory.GIA,
          source_doc="d.txt", source_span="Đơn giá từ 52.000.000 đ/m²", project_id="t", approved=True),
    Claim(id="C002", text="Ngân hàng hỗ trợ vay tối đa 70% giá trị căn hộ.", category=ClaimCategory.VAY,
          source_doc="d.txt", source_span="hỗ trợ vay tối đa 70%", project_id="t", approved=True),
    Claim(id="C003", text="Dự án đã có giấy phép xây dựng số 123/GPXD.", category=ClaimCategory.PHAP_LY,
          source_doc="d.txt", source_span="giấy phép xây dựng số 123/GPXD", project_id="t", approved=True),
]


def node(nid: str, kind: NodeKind, title: str, *, claims=(), tone=Tone.TRUNG_TINH, end=False) -> Node:
    slots = " ".join(f"{{{{{c}}}}}" for c in claims)
    return Node(id=nid, kind=kind, title=title, utterance_template=f"Dạ em xin trả lời anh chị. {slots}".strip(),
                tone=ToneSpec(label=tone), allowed_claims=list(claims), is_terminal=end)


def edge(eid: str, source: str, target: str, intent: str) -> Edge:
    return Edge(id=eid, source=source, target=target, intent=intent, condition=f"khách nói về {intent}",
                examples=[f"câu mẫu một của {intent} {eid}", f"câu mẫu hai khác hẳn cho {intent} {eid}"])


def wide_shallow_tree() -> ScenarioTree:
    """Gốc rẽ thẳng 5 rào cản, trả lời một câu là tới chốt — đúng hình dáng cần sửa."""
    nodes = [node("N001", NodeKind.ROOT, "Chào khách"), node("N090", NodeKind.CLOSE, "Chốt", end=True)]
    edges = []
    for i, intent in enumerate(["gia_cao", "tai_chinh_vay", "phap_ly", "canh_tranh", "thoi_diem"], start=1):
        nodes.append(node(f"N0{10 + i}", NodeKind.ANSWER, f"Trả lời {intent}", claims=["C001"]))
        edges += [edge(f"E0{10 + i}", "N001", f"N0{10 + i}", intent), edge(f"E0{50 + i}", f"N0{10 + i}", "N090", "dong_y")]
    return ScenarioTree(id="T", project_id="t", version="1", title="T", root="N001", nodes=nodes, edges=edges, claims=CLAIMS)


def narrow_deep_tree() -> ScenarioTree:
    """Gốc → 2 nhóm → xử lý rào cản → giằng co (vặn lại / hỏi sâu) → chốt hoặc chuyển người."""
    nodes = [
        node("N001", NodeKind.ROOT, "Chào và hỏi mối quan tâm"),
        node("N010", NodeKind.PROBE, "Nhóm tài chính"),
        node("N011", NodeKind.ANSWER, "Trả lời giá cao", claims=["C001"]),
        node("N012", NodeKind.ANSWER, "Giằng co: vẫn thấy đắt", claims=["C001"]),
        node("N013", NodeKind.ANSWER, "Giằng co: hỏi sang vay", claims=["C002"]),
        node("N020", NodeKind.PROBE, "Nhóm pháp lý"),
        node("N021", NodeKind.ANSWER, "Trả lời pháp lý", claims=["C003"], tone=Tone.THAN_TRONG),
        node("N022", NodeKind.ANSWER, "Giằng co: đòi số giấy phép", claims=["C003"], tone=Tone.THAN_TRONG),
        node("N090", NodeKind.CLOSE, "Hẹn giữ chỗ", end=True),
        node("N091", NodeKind.HANDOFF, "Chuyển chuyên viên pháp lý", end=True),
    ]
    edges = [
        edge("E001", "N001", "N010", "nhom_tai_chinh"),
        edge("E002", "N001", "N020", "nhom_phap_ly_tien_do"),
        edge("E010", "N010", "N011", "gia_cao"),
        edge("E011", "N011", "N012", "van_lai_gia_cao"),
        edge("E012", "N011", "N013", "tai_chinh_vay"),
        edge("E013", "N012", "N090", "dong_y_giu_cho"),
        edge("E014", "N013", "N090", "dong_y_giu_cho"),
        edge("E020", "N020", "N021", "phap_ly"),
        edge("E021", "N021", "N022", "van_lai_phap_ly"),
        edge("E022", "N021", "N013", "tai_chinh_vay"),
        edge("E023", "N022", "N091", "can_chuyen_vien"),
        edge("E024", "N022", "N090", "dong_y_giu_cho"),
    ]
    return ScenarioTree(id="T", project_id="t", version="1", title="T", root="N001", nodes=nodes, edges=edges, claims=CLAIMS)
