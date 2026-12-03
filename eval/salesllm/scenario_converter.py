"""Cầu nối chuyển đổi dữ liệu hai chiều: DealMind ScenarioTree <-> SalesLLM Script."""

from __future__ import annotations

import json
from typing import Any

from src.scenario.personas import CustomerProfile, generate_random_persona
from src.scenario.schema import ScenarioTree


def dealmind_tree_to_salesllm_script(
    tree: ScenarioTree,
    profile: CustomerProfile | None = None,
    script_id: str | None = None,
    language: str = "vi",
) -> dict[str, Any]:
    """Chuyển đổi ScenarioTree của DealMind sang định dạng một dòng JSONL script của SalesLLM."""
    profile = profile or generate_random_persona()
    script_id = script_id or f"{tree.project_id}_{profile.id}"

    # Tổng hợp thông tin sản phẩm từ claims đã duyệt của tree (hỗ trợ cả dict và list)
    claim_items = tree.claims.values() if isinstance(tree.claims, dict) else tree.claims
    product_claims = [c.text for c in claim_items if getattr(c, "approved", True)]
    product_info = "\n- ".join(product_claims[:10]) if product_claims else "Thông tin căn hộ dự án tiêu chuẩn."

    assistant_system_prompt = (
        f"Bạn là nhân viên tư vấn bán hàng chuyên nghiệp cho dự án bất động sản {tree.project_id}.\n"
        f"Mục tiêu của bạn là khai thác nhu cầu, giải quyết các phản đối của khách hàng một cách chân thực "
        f"và hướng tới việc chốt lịch hẹn đi xem nhà mẫu hoặc đặt cọc giữ chỗ.\n\n"
        f"PRODUCT_INFORMATION (private):\n- {product_info}\n\n"
        f"QUY TẮC:\n"
        f"1. Lắng nghe và đồng cảm với nỗi lo của khách trước khi đưa ra giải pháp.\n"
        f"2. Nêu số liệu và dữ kiện chính xác từ thông tin dự án, không bịa đặt số liệu pháp lý hay lợi nhuận.\n"
        f"3. Nói ngắn gọn, tự nhiên, văn phong nói chuyện trực tiếp."
    )

    user_system_prompt = profile.to_salesllm_prompt(language=language)

    # Lấy câu mở đầu làm trigger sentence
    trigger_sentence_vi = (
        "Chào em, anh/chị đang quan tâm tìm hiểu căn hộ bên dự án này, không biết hiện tại còn căn nào phù hợp không?"
    )
    if profile.canh_mo_dau:
        trigger_sentence_vi = profile.canh_mo_dau

    trigger_sentence_en = (
        "Hello, I am interested in exploring apartments in this project. Are there any units currently available?"
    )
    trigger_sentence_zh = (
        "你好，我对你们这个楼盘的项目很感兴趣，不知道现在还有没有合适的房源？"
    )

    return {
        "id": script_id,
        "language": "vietnamese" if language == "vi" else ("english" if language == "en" else "chinese"),
        "user_system_prompt": user_system_prompt,
        "assistant_system_prompt": assistant_system_prompt,
        "trigger_sentence_vi": trigger_sentence_vi,
        "trigger_sentence_en": trigger_sentence_en,
        "trigger_sentence_zh": trigger_sentence_zh,
        "aligned_scenario_used": True,
        "alignment_reason": f"Kịch bản tư vấn bất động sản dự án {tree.project_id} ghép cặp với hồ sơ khách {profile.ten}.",
        "project_id": tree.project_id,
        "difficulty": profile.difficulty,
        "buy_inclination": profile.buy_inclination,
    }


def export_project_to_salesllm_dataset(
    project_id: str,
    output_path: str,
    num_personas: int = 5,
    tree_version: str | None = None,
    language: str = "vi",
) -> int:
    """Tự động xuất toàn bộ dữ liệu dự án BĐS (claims, kịch bản cây) kết hợp các personas
    của DealMind thành tệp JSONL benchmark theo chuẩn SalesLLM.
    """
    from src.scenario.personas import sample_personas
    from src.scenario.store import load_project, load_tree

    proj = load_project(project_id)
    if not proj:
        raise ValueError(f"Không tìm thấy dự án {project_id} trong kho dữ liệu.")

    # Tìm phiên bản cây
    version = tree_version or (proj["trees"][0] if proj.get("trees") else None)
    if not version:
        raise ValueError(f"Dự án {project_id} chưa có phiên bản cây kịch bản nào.")

    tree_dict = load_tree(project_id, version)
    if not tree_dict:
        raise ValueError(f"Không thể đọc cây kịch bản phiên bản {version}")

    tree = ScenarioTree(**tree_dict)
    personas = sample_personas(num_personas, seed=project_id)

    records = []
    for idx, p in enumerate(personas):
        script = dealmind_tree_to_salesllm_script(
            tree=tree,
            profile=p,
            script_id=f"{project_id}_{version[:8]}_{p.id}_{idx+1}",
            language=language,
        )
        records.append(script)

    with open(output_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    return len(records)


def salesllm_script_to_dealmind_specs(script_dict: dict[str, Any]) -> dict[str, Any]:
    """Trích xuất các thông tin cơ bản từ script của SalesLLM sang cấu trúc tham số DealMind."""
    return {
        "id": script_dict.get("id", "script_imported"),
        "difficulty": script_dict.get("difficulty", "medium"),
        "buy_inclination": float(script_dict.get("buy_inclination", 0.5)),
        "user_prompt": script_dict.get("user_system_prompt", ""),
        "assistant_prompt": script_dict.get("assistant_system_prompt", ""),
        "opening_sentence": (
            script_dict.get("trigger_sentence_vi")
            or script_dict.get("trigger_sentence_en")
            or script_dict.get("trigger_sentence_zh")
            or ""
        ),
    }
