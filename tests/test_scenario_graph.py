"""Đồ thị chủ đề lúc luyện tập: persona ảnh hưởng luồng, router, LangGraph — không gọi model thật."""

import json
import re

import pytest

from src.scenario.coach import candidates_for, route_by_keywords, run_turn, start_session
from src.scenario.metrics import evaluate, gate
from src.scenario.personas import (
    BEHAVIOR_STYLES,
    CUSTOMER_PROFILES,
    OBJECTIONS,
    branch_policy,
    build_profile,
    generate_random_persona,
    matrix_combinations,
    sample_personas,
)
from src.scenario.policy import LOCK_MAX_PRESSES, decide, new_agenda, plan_opening
from src.scenario.schema import ScenarioTree, Topic
from src.scenario.seed import OBJECTION_TAXONOMY, build_tree
from src.scenario.topics import INTENT_TOPIC, keyword_topics, node_topic, topic_index
from tests.scenario_fakes import FakeCompletion, ScriptedClient
from tests.scenario_trees import narrow_deep_tree

ALL_TOPICS = {t.value for t in Topic}


def _decide(profile_id, agenda, topic, result, routing=None, **kw):
    return decide(
        agenda=agenda,
        topic=topic,
        grade={"result": result, "missing_numbers": kw.pop("missing", [])},
        routing=routing or {"topics": [topic], "steer_to": None},
        soft_streak=kw.pop("soft_streak", 0),
        closing_attempts=kw.pop("closing_attempts", 0),
        turn_no=kw.pop("turn_no", 1),
        policy=branch_policy(CUSTOMER_PROFILES[profile_id]),
        available=kw.pop("available", ALL_TOPICS),
        max_turns=kw.pop("max_turns", 14),
    )


def _agenda(*intents, active=0):
    a = new_agenda(intents)
    if active is not None:
        a[active]["status"] = "active"
    return a


# --------------------------------------------------------------------------- #
# Danh mục và chủ đề
# --------------------------------------------------------------------------- #


def test_tang_phan_doi_khop_taxonomy_cong_do():
    """Tầng 3 lệch taxonomy thì khách vướng những điều cổng đo A1 không kiểm."""
    assert set(OBJECTIONS) == set(INTENT_TOPIC) == set(OBJECTION_TAXONOMY)


def test_cay_cu_khong_co_topic_van_nap_va_do_nhu_cu():
    """Trường topic là tuỳ chọn: cây lưu trước khi có đồ thị chủ đề vẫn chạy qua 16 chỉ số, ra đúng kết luận."""
    tree = build_tree()
    raw = tree.model_dump(mode="json")
    for n in raw["nodes"]:
        n.pop("topic")
    old = ScenarioTree.model_validate(raw)
    tagged = tree.model_copy(
        update={"nodes": [n.model_copy(update={"topic": node_topic(tree, n)}) for n in tree.nodes]}
    )
    assert gate(evaluate(old, OBJECTION_TAXONOMY)) == gate(evaluate(tagged, OBJECTION_TAXONOMY))


def test_moi_canh_cua_cay_mau_deu_co_chu_de():
    tree = build_tree()
    index = topic_index(tree)
    assert sum(len(v) for v in index.values()) == sum(1 for e in tree.edges if tree.node(e.target))
    assert Topic.CHINH_SACH_GIA in index and Topic.PHAP_LY in index


def test_router_tu_khoa_khi_model_loi():
    assert keyword_topics("Lãi suất ngân hàng hỗ trợ vay 70% anh ạ")[0] == Topic.TAI_CHINH_VAY
    r = route_by_keywords("Anh có muốn giữ chỗ căn này hôm nay không ạ?", "chinh_sach_gia")
    assert r["closing"] and r["steer_to"] == "chot_sale" and r["by_code"]


# --------------------------------------------------------------------------- #
# Persona ảnh hưởng luồng — policy
# --------------------------------------------------------------------------- #


def test_mo_dau_khac_nhau_theo_ho_so():
    """Không còn dùng chung một nút gốc: mỗi hồ sơ mở lời ở chủ đề của mình."""
    available = {t.value for t in topic_index(build_tree())}
    opening = {
        pid: plan_opening(new_agenda(p.objections), branch_policy(p), p.opening_topic.value, available).decision
        for pid, p in CUSTOMER_PROFILES.items()
    }
    assert opening["nong_tinh"].next_topic == "chinh_sach_gia"
    assert opening["phan_tich"].next_topic == "phap_ly"
    assert opening["de_dat"].next_topic == "kham_pha_nhu_cau"
    assert all(d.mode == "open" for d in opening.values())


def test_khach_nong_tinh_ngat_loi_khi_sale_nan_o_tien_ich():
    agenda = _agenda("gia_cao", "canh_tranh")
    tien_ich = {"topics": ["chi_tiet_san_pham"], "steer_to": None}
    r1 = _decide("nong_tinh", agenda, "chinh_sach_gia", "lech_huong", tien_ich)
    assert r1.decision.mode == "press" and r1.soft_streak == 1
    r2 = _decide("nong_tinh", r1.agenda, "chinh_sach_gia", "lech_huong", tien_ich, soft_streak=r1.soft_streak)
    assert r2.decision.mode == "interrupt"
    assert r2.decision.interrupt and r2.decision.next_topic == "chinh_sach_gia"
    assert r2.soft_streak == 0
    # thắc mắc giá đã hết lượt hỏi lại nhưng khách tự kéo về giá → mở lại, chấm tiếp theo nó
    assert r2.decision.objection == "gia_cao" and r2.agenda[0]["status"] == "active"
    r3 = _decide("nong_tinh", r2.agenda, "chinh_sach_gia", "thieu_can_cu", {"topics": ["chinh_sach_gia"]})
    assert r3.agenda[0]["status"] == "unresolved"  # chỉ thêm đúng một lần, không hỏi lại vô hạn


def test_khach_nong_tinh_khong_theo_sale_sang_chu_de_khong_quan_tam():
    r = _decide("nong_tinh", _agenda("gia_cao", "canh_tranh"), "chinh_sach_gia", "dat",
                {"topics": ["chinh_sach_gia"], "steer_to": "chi_tiet_san_pham"})
    assert r.decision.mode == "new" and r.decision.next_topic == "so_sanh_doi_thu"


def test_khach_phan_tich_khoa_chu_de_phap_ly_khi_thieu_so_lieu():
    r = _decide("phan_tich", _agenda("phap_ly", "tai_chinh_vay"), "phap_ly", "thieu_can_cu",
                {"topics": ["chot_sale"], "steer_to": "chot_sale"}, missing=["C005 — chưa nêu số"])
    assert r.decision.mode == "press" and r.decision.locked
    assert r.decision.next_topic == "phap_ly"


def test_khach_phan_tich_khong_chot_khi_con_thac_mac_so_lieu():
    agenda = _agenda("phap_ly", "tai_chinh_vay")
    agenda[0]["followups"] = LOCK_MAX_PRESSES - 1
    r = _decide("phan_tich", agenda, "phap_ly", "thieu_can_cu")
    assert agenda is not r.agenda and r.agenda[0]["status"] == "unresolved"
    # thắc mắc còn lại xong thì tới lúc chốt — nhưng khách từ chối vì pháp lý chưa có số
    r.agenda[1]["status"] = "resolved"
    end = _decide("phan_tich", r.agenda, "tai_chinh_vay", "dat", active=None)
    assert end.decision.done and end.decision.outcome == "khong_chot"
    assert "pháp lý" in end.decision.reason


def test_sale_dan_sang_chu_de_khach_quan_tam_thi_khach_theo():
    r = _decide("de_dat", _agenda("phap_ly", "tien_do_ban_giao"), "phap_ly", "dat",
                {"topics": ["phap_ly", "tien_do_ban_giao"], "steer_to": "tien_do_ban_giao"})
    assert r.decision.mode == "follow_sale" and r.decision.objection == "tien_do_ban_giao"
    assert [o["status"] for o in r.agenda] == ["resolved", "active"]


def test_sale_lang_tranh_thi_khach_hoi_lai_khong_theo_sale():
    r = _decide("de_dat", _agenda("phap_ly", "tien_do_ban_giao"), "phap_ly", "lech_huong",
                {"topics": ["tien_do_ban_giao"], "steer_to": "tien_do_ban_giao"})
    assert r.decision.mode == "press" and r.decision.next_topic == "phap_ly"


def test_chua_het_thac_mac_thi_khong_cho_nhay_sang_chot():
    r = _decide("de_dat", _agenda("phap_ly", "tien_do_ban_giao"), "phap_ly", "dat",
                {"topics": ["chot_sale"], "steer_to": "chot_sale"})
    assert r.decision.next_topic == "tien_do_ban_giao"


def test_khach_de_dat_dang_tham_do_phai_chot_nhieu_lan():
    need = branch_policy(CUSTOMER_PROFILES["de_dat"]).closing_attempts
    assert need == 3  # dè dặt (2) + đang thăm dò (+1)
    r = _decide("de_dat", _agenda("phap_ly", active=None), "chot_sale", "dat")
    for _ in range(need - 1):
        assert not r.decision.done
        r = _decide("de_dat", r.agenda, "chot_sale", "dat", closing_attempts=r.closing_attempts)
    assert r.decision.done and r.decision.outcome == "chot"


def test_khach_ca_tin_chap_nhan_cau_thieu_can_cu_khach_khac_thi_hoi_lai():
    kw = dict(routing={"topics": ["chinh_sach_gia"], "steer_to": None})
    assert _decide("ca_tin", _agenda("gia_cao", "kha_nang_chi_tra"), "chinh_sach_gia", "thieu_can_cu", **kw).agenda[0]["status"] == "resolved"
    assert _decide("nong_tinh", _agenda("gia_cao", "kha_nang_chi_tra"), "chinh_sach_gia", "thieu_can_cu", **kw).decision.mode == "press"


def test_het_luot_thi_ket_thuc():
    r = _decide("de_dat", _agenda("phap_ly"), "phap_ly", "thieu_can_cu", turn_no=14, max_turns=14)
    assert r.decision.done and r.decision.outcome == "het_luot"


def test_chu_de_khong_co_noi_dung_thi_bo_qua_thac_mac():
    r = _decide("nong_tinh", _agenda("gia_cao", "canh_tranh", "thoi_diem"), "chinh_sach_gia", "dat",
                available={"chinh_sach_gia", "thuong_luong"})
    assert r.agenda[1]["status"] == "skipped"
    assert r.decision.objection == "thoi_diem"


def test_ho_so_dung_san_co_xung_ho_co_dinh():
    """Model hay lẫn anh/chị giữa các lượt khi hồ sơ không nói rõ."""
    assert {k: p.xung_ho for k, p in CUSTOMER_PROFILES.items()} == {
        "de_dat": "anh", "nong_tinh": "chị", "phan_tich": "anh", "ca_tin": "chị"
    }


# --------------------------------------------------------------------------- #
# Ma trận hồ sơ khách
# --------------------------------------------------------------------------- #


def test_ma_tran_du_36_to_hop_va_moi_phong_cach_co_ho_so_dung_san():
    assert len(matrix_combinations()) == 4 * 3 * 3
    assert set(CUSTOMER_PROFILES) == set(BEHAVIOR_STYLES)


def test_cung_seed_ra_cung_khach_khac_seed_ra_khach_khac():
    a, b = generate_random_persona(seed=7), generate_random_persona(seed=7)
    assert a == b
    assert len({generate_random_persona(seed=s).spec()["ten_goi"] + generate_random_persona(seed=s).id
                for s in range(40)}) > 10


def test_bien_da_chon_thi_giu_nguyen_bien_bo_trong_thi_ngau_nhien():
    ps = [generate_random_persona(seed=s, behavior_style="phan_tich", primary_objection="random") for s in range(30)]
    assert {p.behavior_style for p in ps} == {"phan_tich"}
    assert {p.primary_objection for p in ps} == {"gia", "phap_ly", "dong_tien"}


def test_hon_chuc_ho_so_phu_deu_ma_tran():
    ps = sample_personas(36, seed=1)
    assert {(p.behavior_style, p.buying_intent, p.primary_objection) for p in ps} == set(matrix_combinations())
    assert all(1 <= len(p.objections) <= 4 for p in ps)


def test_bien_ma_tran_doi_luong_hoi_thoai():
    nong_phap_ly = branch_policy(build_profile("nong_tinh", "dang_so_sanh", "phap_ly"))
    assert nong_phap_ly.interrupt_after == 2 and nong_phap_ly.interrupt_to[0] == "phap_ly"  # kéo về đúng mối quan tâm
    phan_dong_tien = branch_policy(build_profile("phan_tich", "tham_do", "dong_tien"))
    assert "tai_chinh_vay" in phan_dong_tien.lock_topics and phan_dong_tien.interrupt_after is None
    assert branch_policy(build_profile("ca_tin", "san_sang_chot", "gia")).lenient
    assert branch_policy(build_profile("de_dat", "san_sang_chot", "gia")).closing_attempts == 1
    assert build_profile("de_dat", "tham_do", "gia").opening_topic == Topic.KHAM_PHA_NHU_CAU
    assert build_profile("de_dat", "dang_so_sanh", "gia").objections == ("gia_cao", "kha_nang_chi_tra", "canh_tranh")


def test_ma_la_bao_loi_kem_danh_sach_hop_le():
    with pytest.raises(ValueError, match="behavior_style «hung_hang»"):
        build_profile("hung_hang", "tham_do", "gia")
    with pytest.raises(ValueError, match="buying_intent"):
        generate_random_persona(buying_intent="mua_ngay")


# --------------------------------------------------------------------------- #
# Đồ thị LangGraph chạy trọn một phiên với client giả
# --------------------------------------------------------------------------- #


def test_khach_mo_loi_truoc_theo_ho_so():
    tree = build_tree()
    client = ScriptedClient()
    out = start_session(tree, CUSTOMER_PROFILES["nong_tinh"], client=client)
    assert client.calls == ["customer"]
    assert out["topic"] == "chinh_sach_gia"
    edge_ids = {e.id for e in topic_index(tree)[Topic.CHINH_SACH_GIA]}
    assert out["customer"]["edge_id"] in edge_ids
    assert out["expected_node"] == next(e.target for e in tree.edges if e.id == out["customer"]["edge_id"])
    assert out["objections"][0]["status"] == "active"


def test_mot_luot_cham_va_dinh_tuyen_roi_khach_noi_tiep():
    tree = build_tree()
    client = ScriptedClient(grades=["dat"], routes=[{"chu_de": ["chinh_sach_gia"], "dan_sang": None, "chot": False}])
    profile = CUSTOMER_PROFILES["nong_tinh"]
    state = start_session(tree, profile, client=client)
    out = run_turn(tree, profile, state, "Dạ đơn giá hiện tại là 52 triệu một mét vuông ạ", client=client)
    assert sorted(client.calls) == ["customer", "customer", "grader", "router"]
    assert out["grade"]["result"] == "dat" and not out["routing"]["by_code"]
    # hàng đợi của nong_tinh (đang so sánh · quan tâm giá): gia_cao, kha_nang_chi_tra, canh_tranh.
    # gia_cao đã được trả lời → sang kha_nang_chi_tra, vẫn trong chủ đề giá
    assert [o["intent"] for o in out["objections"]] == ["gia_cao", "kha_nang_chi_tra", "canh_tranh"]
    assert [o["status"] for o in out["objections"]] == ["resolved", "active", "pending"]
    assert out["decision"]["mode"] == "new" and out["topic"] == "chinh_sach_gia"
    assert [h["role"] for h in out["history"]] == ["khach", "sale", "khach"]
    assert out["turn_no"] == 1


def test_router_hong_thi_luot_van_chay_bang_tu_khoa():
    tree = build_tree()
    client = ScriptedClient(grades=["thieu_can_cu"], router_error=True)
    profile = CUSTOMER_PROFILES["de_dat"]
    state = start_session(tree, profile, client=client)
    out = run_turn(tree, profile, state, "Dạ về pháp lý dự án đã có giấy phép xây dựng ạ", client=client)
    assert out["routing"]["by_code"] and "phap_ly" in out["routing"]["topics"]
    assert out["customer"] is not None


def test_hoi_lai_giu_nguyen_canh_de_thuoc_cham_khong_doi():
    tree = build_tree()
    index = topic_index(tree)
    edge = index[Topic.PHAP_LY][0]
    decision = {"next_topic": "phap_ly", "mode": "press", "objection": "phap_ly"}
    assert [e.id for e in candidates_for(index, decision, {"last_edge": edge.id, "asked": [edge.id]})] == [edge.id]


def test_hoi_lai_uu_tien_canh_giang_co_di_ra_tu_nut_vua_tra_loi():
    """Cây có vòng giằng co thì khách vặn lại bằng đúng nhánh cây chuẩn bị cho nút sale vừa trả lời —
    thước chấm chuyển sang nút giằng co sâu hơn, không lặp lại câu chuẩn cũ."""
    index = topic_index(narrow_deep_tree())
    press = {"next_topic": "chinh_sach_gia", "mode": "press", "objection": "gia_cao"}
    state = {"expected_node": "N011", "last_edge": "E010", "asked": ["E010"]}
    assert [e.id for e in candidates_for(index, press, state)] == ["E011"]  # van_lai_gia_cao → N012
    # thắc mắc mới về vay: nhánh hỏi sâu đi ra từ nút vừa trả lời đứng đầu
    new = {"next_topic": "tai_chinh_vay", "mode": "new", "objection": "tai_chinh_vay"}
    assert candidates_for(index, new, state)[0].id == "E012"


def test_phien_ket_thuc_khi_chot_thanh_cong():
    tree = build_tree()
    client = ScriptedClient(grades=["dat"])
    profile = build_profile("ca_tin", "san_sang_chot", "gia")
    state = start_session(tree, profile, client=client)
    for _ in range(6):
        state = run_turn(tree, profile, state, "Dạ em gửi anh bảng giá và mời anh giữ chỗ hôm nay ạ", client=client)
        if state["done"]:
            break
    assert state["done"] and state["outcome"] == "chot"


class CustomCustomerScriptedClient(ScriptedClient):
    def __init__(self, customer_replies=None, **kw):
        super().__init__(**kw)
        self.customer_replies = list(customer_replies or [])

    def _create(self, **kw):
        system = kw["messages"][0]["content"]
        user = kw["messages"][1]["content"]
        if system.startswith("Bạn ĐÓNG VAI KHÁCH"):
            self.calls.append("customer")
            ids = re.findall(r"^(E\d+) ·", user, flags=re.M)
            text = self._next(self.customer_replies) if self.customer_replies else "Khách hỏi tiếp em ơi"
            payload = {"edge_id": ids[0], "confidence": 0.9, "cau_khach": text, "cam_xuc": "nghi_ngo"}
            return FakeCompletion(json.dumps(payload, ensure_ascii=False))
        return super()._create(**kw)


def test_khach_tu_choi_som_trong_luot_chay_giu_cau_va_trang_thai_terminal():
    tree = build_tree()
    profile = CUSTOMER_PROFILES["nong_tinh"]
    # Lượt mở đầu khách nói bình thường; lượt 1 khách từ chối sớm bằng tín hiệu tự nhiên
    client = CustomCustomerScriptedClient(
        customer_replies=["Dạ chào em", "Thôi nhé em, để anh suy nghĩ thêm"],
        grades=["dat"],
        routes=[{"chu_de": ["chinh_sach_gia"], "dan_sang": None, "chot": False}],
    )
    s0 = start_session(tree, profile, client=client)
    assert not s0["done"]
    assert s0["customer_text"] == "Dạ chào em"

    s1 = run_turn(tree, profile, s0, "Dạ giá căn hộ là 52 triệu một mét vuông ạ", client=client)
    # Khách phát ngôn từ chối sớm: phiên phải kết thúc với done=True, outcome=tu_choi_som
    assert s1["done"] is True
    assert s1["outcome"] == "tu_choi_som"
    # Phát ngôn cuối cùng của khách phải được bảo lưu ở customer payload, customer_text, history
    assert s1["customer"]["text"] == "Thôi nhé em, để anh suy nghĩ thêm"
    assert s1["customer_text"] == "Thôi nhé em, để anh suy nghĩ thêm"
    assert s1["history"][-1] == {"role": "khach", "text": "Thôi nhé em, để anh suy nghĩ thêm", "topic": s1["topic"]}

    # Lượt gọi run_turn tiếp theo trên trạng thái đã done phải giữ nguyên trạng thái terminal, không gọi thêm model
    calls_before = len(client.calls)
    s2 = run_turn(tree, profile, s1, "Dạ em xin phép giải thích thêm về chiết khấu ạ", client=client)
    assert s2["done"] is True
    assert s2["outcome"] == "tu_choi_som"
    assert s2["customer"]["text"] == "Thôi nhé em, để anh suy nghĩ thêm"
    assert s2["customer_text"] == "Thôi nhé em, để anh suy nghĩ thêm"
    assert len(client.calls) == calls_before


def test_khach_tu_choi_som_ngay_luot_mo_dau():
    tree = build_tree()
    profile = CUSTOMER_PROFILES["de_dat"]
    client = CustomCustomerScriptedClient(customer_replies=["Chào em nhé, anh có việc bận rồi"])
    out = start_session(tree, profile, client=client)
    assert out["done"] is True
    assert out["outcome"] == "tu_choi_som"
    assert out["customer"]["text"] == "Chào em nhé, anh có việc bận rồi"
    assert out["customer_text"] == "Chào em nhé, anh có việc bận rồi"
    assert out["history"][-1]["text"] == "Chào em nhé, anh có việc bận rồi"

    # run_turn kế tiếp vẫn terminal
    calls_before = len(client.calls)
    out2 = run_turn(tree, profile, out, "Dạ anh ơi em gửi tài liệu ạ", client=client)
    assert out2["done"] is True
    assert out2["outcome"] == "tu_choi_som"
    assert out2["customer"]["text"] == "Chào em nhé, anh có việc bận rồi"
    assert len(client.calls) == calls_before


def test_sale_trich_dan_tu_choi_khong_lam_ket_thuc_phien():
    tree = build_tree()
    profile = CUSTOMER_PROFILES["nong_tinh"]
    # Sale trích dẫn câu từ chối của khách, nhưng khách nói câu hỏi bình thường
    client = CustomCustomerScriptedClient(
        customer_replies=["Dạ chào em", "Vậy tiến độ thanh toán thế nào em?"],
        grades=["dat"],
        routes=[{"chu_de": ["chinh_sach_gia"], "dan_sang": None, "chot": False}],
    )
    s0 = start_session(tree, profile, client=client)
    assert not s0["done"]

    sale_quoting_refusal = "Dạ anh vừa bảo 'thôi nhé, để anh suy nghĩ thêm' nhưng em xin báo giá chiết khấu ạ"
    s1 = run_turn(tree, profile, s0, sale_quoting_refusal, client=client)
    # Câu sale trích dẫn từ chối không được kết thúc phiên
    assert s1["done"] is False
    assert s1["outcome"] is None
    assert s1["customer"]["text"] == "Vậy tiến độ thanh toán thế nào em?"
