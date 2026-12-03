"""Đường dịch bằng mô hình dịch máy thuần (Hunyuan-MT) của eval/translate_selling_vi.py — dùng mô hình giả, không gọi mạng."""

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("translate_selling_vi_mt", ROOT / "eval" / "translate_selling_vi.py")
tv = importlib.util.module_from_spec(spec)
sys.modules["translate_selling_vi_mt"] = tv
spec.loader.exec_module(tv)

PERSON = ('basic_info\n{"age_group": "45-55", "gender": "male", "location": "上海", "occupation": "退休教师"}\n'
          "motivations\n想为孩子攒教育金\npain_points\n担心存款保险不够\ndecision_factors\n看重安全\n"
          "communication_preferences\n喜欢面对面\nlanguage\nchinese")


class FakeMT:
    """Giả lập Hunyuan-MT: trả về một bảng dịch cố định; `broken` làm hỏng N lần đầu để thử đường thử lại."""

    def __init__(self, table: dict[str, str], broken: int = 0):
        self.table, self.broken, self.prompts = table, broken, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        prompt = kw["messages"][0]["content"]
        self.prompts.append(prompt)
        source = prompt.split("\n\n", 1)[1]
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None)
        # Không có trong bảng: trả câu giả lập tiếng Việt, giữ nguyên các con số của nguồn để qua được bước kiểm tra số liệu
        text = self.table.get(source, "Bản dịch giả lập " + " ".join(re.findall(r"\d[\d.,]*\d|\d", source)))
        if self.broken > 0 and "500,000" in source:
            self.broken -= 1
            text = "Gửi tiền nhé"  # thiếu con số 500000 → phải bị bắt và thử lại
        return SimpleNamespace(usage=usage, choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=text))])


def test_units_are_expanded_and_glossary_terms_pinned_before_translation():
    assert tv.expand_units("存50万元，利率2.5%，3千块，2.5亿") == "存500,000元，利率2.5%，3,000块，250,000,000"
    pinned = tv.pin_glossary("50万以内本息受存款保险保障，可用支付宝办理")
    assert "bảo hiểm tiền gửi" in pinned and "Alipay" in pinned and "存款保险" not in pinned
    assert tv.normalize_currency("Gửi 500.000 CNY và 20 yuan") == "Gửi 500.000 tệ và 20 tệ"


def test_glossary_pins_skip_currency_units_and_use_the_first_short_form():
    pins = dict(tv.glossary_pins())
    assert "元" not in pins and "万" not in pins  # đơn vị tiền tệ xử lý riêng, không ghim
    assert pins["理财"] == "quản lý tài sản"  # «a/b» → a
    assert pins["手机银行"] == "ngân hàng di động"  # bỏ phần giải thích trong ngoặc
    assert list(pins)[0] == max(pins, key=len)  # cụm dài thay trước


def test_mt_message_pins_pronouns_checks_numbers_and_retries_with_a_hotter_sample():
    words = tv.address_words("45-55", "male")
    good = "Chào anh, em gợi ý anh gửi 500.000 tệ ạ."
    fake = FakeMT({"Chào anh，em建议anh存500,000 tệ": good}, broken=1)
    out, errors, used = tv.mt_message(fake, "m", 3, "assistant", "您好，我建议您存50万元", words, tv.Meter())
    assert out == good and errors == [] and used == 2
    assert len(fake.prompts) == 2 and all(x.startswith(tv.ZH_PROMPT) for x in fake.prompts)
    assert fake.prompts[0].endswith("Chào anh，em建议anh存500,000 tệ")  # chào hỏi + đại từ ghim, 万 khai triển, 元 → tệ


def test_mt_message_reports_errors_when_every_attempt_fails():
    words = tv.address_words("25-35", "female")
    fake = FakeMT({}, broken=99)
    out, errors, used = tv.mt_message(fake, "m", 7, "user", "我想存50万元", words, tv.Meter())
    assert used == 3 and any("message 7: numbers missing" in e for e in errors) and out == "Gửi tiền nhé"


def test_customer_calling_self_em_is_rejected_by_the_mt_path_too():
    words = tv.address_words("45-55", "male")
    fake = FakeMT({"tôi看了条款": "Em vừa xem điều khoản."})
    _, errors, used = tv.mt_message(fake, "m", 2, "user", "我看了条款", words, tv.Meter())
    assert used == 3 and any("self as 'em'" in e for e in errors)


def test_translate_record_mt_returns_the_same_contract_as_the_chat_path():
    record = {
        "id": "r1", "category": "bank_deposits", "difficulty": "easy", "buy_propensity": 0.8, "soft_user_made_decision_turn": 3,
        "requested_length": "4", "actual_length": "4", "user_persona": next(iter(tv.GLOSSARY["personas"])),
        "scenario": {"scenario": "bank_deposits", "person_info": PERSON},
        "product": {"scope": "products", "product_info": json.dumps({"Product Information": "Rate is 2.5%."})},
        "alignment_reason": "客户想长期储蓄", "messages": [
            {"role": "user", "content": "我想存50万元"}, {"role": "assistant", "content": "您好，利率2.5%"}],
    }
    fake = FakeMT({"tôi想存500,000 tệ": "Tôi muốn gửi 500.000 tệ.", "Chào anh， lãi suất 2.5%": "Chào anh, lãi suất 2,5%."})
    result = tv.translate_record_mt(fake, "m", record, tv.Meter())
    assert result["errors"] == [] and result["attempts"] == 1
    out = result["out"]
    assert out["messages"] == ["Tôi muốn gửi 500.000 tệ.", "Chào anh, lãi suất 2,5%."]
    assert out["occupation"] == "giáo viên đã nghỉ hưu" and out["location"] == "Thượng Hải"  # tra từ bảng thuật ngữ, không gọi mô hình
    assert set(tv.PROFILE_FIELDS) <= set(out) and json.loads(out["product_info"])["Product Information"].startswith("Bản dịch giả lập")
    vi = tv.to_vi_record(record, result, "m")
    assert vi["messages"][1]["content"] == "Chào anh, lãi suất 2,5%." and vi["translation"]["checks_passed"]
    assert "lượt thứ 3" in vi["user_system_prompt"] and not tv.HAN.search(vi["assistant_system_prompt"].split("PRODUCT_INFORMATION")[0])


def test_sale_pronouns_are_normalized_when_the_chinese_source_has_no_subject():
    words = tv.address_words("45-55", "female")  # khách nữ trung niên: sale gọi «chị», tự xưng «em»
    text = "Chào bạn! Tôi xin giới thiệu sản phẩm của chúng tôi. Quý khách cứ yên tâm, bạn bè của bạn cũng dùng."
    assert tv.normalize_pronouns(text, "assistant", words) == (
        "Chào chị! Em xin giới thiệu sản phẩm của bên em. Chị cứ yên tâm, bạn bè của chị cũng dùng.")


def test_customer_pronouns_follow_age_and_the_salesperson_is_always_called_em_or_chau():
    young = tv.address_words("25-35", "male")
    assert tv.normalize_pronouns("Có thể bạn giới thiệu giúp tôi? Công ty các bạn thế nào?", "user", young) == (
        "Có thể em giới thiệu giúp tôi? Công ty bên em thế nào?")
    elder = tv.address_words("65+", "female")
    assert tv.normalize_pronouns("Tôi muốn hỏi bạn một chút.", "user", elder) == "Bác muốn hỏi cháu một chút."


def test_money_is_pinned_to_te_so_the_model_cannot_convert_it_to_dong():
    assert tv.pin_money("三个装129块，单独买减5块钱") == "三个装129 tệ，单独买减5 tệ"
    assert tv.pin_money("几十块就能拿下，不输百元以上的") == "几十 tệ就能拿下，不输百 tệ以上的"
    assert tv.pin_money(tv.expand_units("存50万元")) == "存500,000 tệ"
    assert tv.pin_money("付100美元或200港元") == "付100美元或200港元"  # ngoại tệ khác giữ nguyên
    assert tv.pin_money("送一块面膜，两块蛋糕") == "送一块面膜，两块蛋糕"  # 块 là lượng từ «miếng»
    assert tv.pin_money("三块钱，一元素") == "三 tệ，一元素"


def test_translation_that_converts_yuan_to_dong_fails_the_checks():
    assert any("Vietnamese đồng" in e for e in tv._check_pairs([("message 1", "三个装129块", "Ba cái 129 đồng thôi")]))
    assert any("Vietnamese đồng" in e for e in tv._check_pairs([("message 1", "几十块", "Chỉ vài chục nghìn đồng")]))
    ok = "Em đồng ý, hợp đồng này hợp với cộng đồng, giá 129 tệ"
    assert not any("đồng" in e for e in tv._check_pairs([("message 1", "我同意，合同适合社区，价格129块", ok)]))


def test_greetings_and_kinship_terms_are_pinned_without_doubling_the_address():
    elder = tv.address_words("65+", "male")
    assert tv.pin_pronouns("叔叔您问得真贴心！您好", "assistant", elder) == "bác问得真贴心！Chào bác"
    young = tv.address_words("25-35", "female")
    assert tv.pin_pronouns("你好呀，我想买", "user", young) == "Chào em呀，tôi想买"


def test_customer_we_stays_chung_toi_for_older_customers():
    mid = tv.address_words("50-59", "female")
    assert tv.normalize_pronouns("Chúng tôi ở phòng thí nghiệm, tôi lo lắm", "user", mid) == "Chúng tôi ở phòng thí nghiệm, cô lo lắm"


def test_customer_self_em_is_caught_after_an_opening_adverb():
    assert tv.CUSTOMER_SELF_EM.search("Gần đây em đang muốn chọn một loại kem")
    assert not tv.CUSTOMER_SELF_EM.search("Em xem lại giúp anh nhé")


def test_compound_chinese_amounts_expand_without_gluing_digits_together():
    assert tv.expand_units("56岁保50万20年交") == "56岁保500,000 20年交"  # hai số lượng riêng: 50万 bảo hiểm, 20 năm đóng
    assert tv.expand_units("总保费就是10万4千，加上") == "总保费就是104,000，加上"
    assert tv.expand_units("总共就是3万2对吧？") == "总共就是32,000对吧？"  # khẩu ngữ 3万2 = 32.000
    assert tv.expand_units("3千5百块，1.5万，保50万5年交") == "3,500块，15,000，保500,000 5年交"


def test_kinship_vocatives_in_sale_speech_follow_the_pinned_address():
    assert tv.pin_pronouns("阿姨，这款是69元", "assistant", tv.address_words("65+", "female")) == "bác，这款是69元"
    mid = tv.address_words("50-59", "female")
    assert tv.pin_pronouns("阿姨/叔叔您好，孩子的阿姨也说好", "assistant", mid) == "Chào cô，孩子的阿姨也说好"  # người thứ ba giữ nguyên


def test_dong_amounts_that_match_the_source_number_are_relabelled_as_te():
    src = tv.expand_units("价格129块，50万以内，几十块")
    out = tv.normalize_currency("Giá 129 đồng, gửi 500.000 đồng, vài chục nghìn đồng, hợp đồng 2 năm", src)
    assert out == "Giá 129 tệ, gửi 500.000 tệ, vài chục nghìn đồng, hợp đồng 2 năm"  # giá trị đã bị quy đổi thì để kiểm tra bắt
    assert any("Vietnamese đồng" in e for e in tv._check_pairs([("message 1", src, out)]))


def test_numbers_written_as_words_are_accepted_but_dollars_are_rejected():
    assert tv._check_pairs([("message 1", "1个老师只带4个学生，0刺激", "Mỗi giáo viên chỉ dạy 4 học viên, không gây kích ứng")]) == []
    errors = tv._check_pairs([("message 1", "5200一年", "Năm 2020 phải không? 104.000 đô la")])
    assert any("['5200']" in e for e in errors) and any("dollars" in e for e in errors)


def test_glossary_pins_depend_on_the_category():
    assert tv.pin_glossary("提前取的部分按活期算，定期三年", "bank_deposits") == "提前取的部分按 không kỳ hạn 算， có kỳ hạn 三年"
    assert tv.pin_glossary("野外设备定期检查，5年质保", "products") == "野外设备定期检查，5年 bảo hành"  # «định kỳ», không phải «có kỳ hạn»


def test_demand_deposit_translated_as_term_deposit_is_retried_in_bank_records():
    words = tv.address_words("45-55", "male")
    wrong, right = "Phần rút trước hạn tính theo lãi suất có kỳ hạn.", "Phần rút trước hạn tính theo lãi suất không kỳ hạn."
    fake = FakeMT({"提前取的部分按 không kỳ hạn 算": wrong}, broken=0)
    _, errors, used = tv.mt_message(fake, "m", 5, "assistant", "提前取的部分按活期算", words, tv.Meter(), "bank_deposits")
    assert used == 3 and any("活期 must be translated as 'không kỳ hạn'" in e for e in errors)
    fake = FakeMT({"提前取的部分按 không kỳ hạn 算": right})
    assert tv.mt_message(fake, "m", 5, "assistant", "提前取的部分按活期算", words, tv.Meter(), "bank_deposits")[1] == []


def test_chinese_numeral_amounts_expand_but_ranges_and_idioms_do_not():
    assert tv.expand_units("个人转十万应急，来就是十四万四，一年一万二") == "个人转100,000应急，来就是144,000，一年12,000"
    assert tv.expand_units("每年加一两千，千万别买，万一出事") == "每年加一两千，千万别买，万一出事"


def test_dollar_and_word_amounts_are_relabelled_only_when_they_match_the_source():
    src = "398 tệ一年，好几千，几十块"
    assert tv.normalize_currency("398 đô la, hàng nghìn đồng, vài chục nghìn đồng", src) == (
        "398 tệ, hàng nghìn tệ, vài chục nghìn đồng")  # «chục nghìn» cho 几十 = đã quy đổi giá trị → giữ để kiểm tra bắt
    assert tv.normalize_currency("10 đô la quy đổi", "10刀换算成人民币是68元") == "10 đô la quy đổi"  # 刀 = đô la thật
    assert tv._check_pairs([("message 1", "10刀换算成人民币是68元", "10 đô la quy đổi thành 68 tệ")]) == []


def test_demand_deposit_paraphrases_pass_but_inverted_meaning_fails():
    must = {"活期": tv.MUST_KEEP["活期"]}
    ok = "Lãi suất 1,5% cao hơn so với việc gửi không có kỳ hạn"
    assert tv.check_message("message 1", "user", "1.5%的利率确实比活期高", ok, must) == []
    bad = "Phần rút trước hạn tính theo lãi suất có kỳ hạn"
    assert tv.check_message("message 1", "user", "提前支取按活期算", bad, must)


def test_failing_message_falls_back_to_sentence_by_sentence_translation():
    words = tv.address_words("45-55", "male")
    zh = "换新的24小时从提交开始算。我们1小时内审核。"
    fake = FakeMT({"换新的24小时从提交开始算。 bên em1小时内审核。": "Bên em duyệt trong 1 giờ.",  # cả tin: bỏ mất câu đầu
                   "换新的24小时从提交开始算。": "Thời hạn đổi mới 24 giờ tính từ lúc gửi.",
                   "bên em1小时内审核。": "Bên em duyệt trong 1 giờ."})
    out, errors, _ = tv.mt_message(fake, "m", 12, "assistant", zh, words, tv.Meter())
    assert errors == [] and out == "Thời hạn đổi mới 24 giờ tính từ lúc gửi. Bên em duyệt trong 1 giờ."


def test_wan_yi_in_a_message_does_not_switch_off_the_number_check():
    errors = tv._check_pairs([("message 1", "万一生病怎么办？保障只到70岁", "Lỡ bị bệnh thì sao? Chỉ bảo vệ đến tuổi già")])
    assert any("['70']" in e for e in errors)
    assert tv._check_pairs([("message 1", "存50万", "gửi 500.000 tệ")]) == []  # nguồn chưa khai triển (đường GPT): bỏ qua


def test_addressing_the_other_party_in_the_third_person_is_flagged():
    young = tv.address_words("25-35", "male")
    errors = tv.check_message("message 27", "user", "我决定不买。虽然你们提供了检测报告", "Tôi quyết định không mua. Mặc dù bên họ cung cấp báo cáo",
                              {}, young)
    assert any("third person: bên họ" in e for e in errors)
    errors = tv.check_message("message 2", "assistant", "您的需求很适合这款", "Nhu cầu của anh ấy rất phù hợp", {}, young)
    assert any("anh ấy" in e for e in errors)
    # nói về người thứ ba thật (博主/她) thì không bắt
    assert tv.check_message("message 5", "assistant", "您看博主的测评，她说很好", "Anh xem đánh giá của blogger, cô ấy nói rất tốt",
                            {}, tv.address_words("25-35", "female")) == []


def test_jin_is_pinned_to_can_and_kg_mistranslation_is_flagged():
    assert tv.pin_jin("能撑起150斤的设备，重12公斤") == "能撑起150 cân的设备，重12公斤"
    assert any("150斤" in e for e in tv.check_message("message 2", "assistant", "能撑起150斤", "chịu được 150 kg", {}))


def test_zhe_discounts_converted_to_percent_off_are_not_missing_numbers():
    assert tv.missing_numbers("批量10根能申请到9折优惠", "mua 10 sợi được chiết khấu 10%") == []
    assert tv.missing_numbers("原有的85折折扣", "mức chiết khấu 15%") == []
    assert tv.missing_numbers("8.5折", "giảm 15%") == []
    assert tv.missing_numbers("9折优惠", "giảm giá") == ["9"]  # mất hẳn mức giảm → vẫn bắt


def test_term_deposit_pins_and_checks_apply_only_to_bank_deposit_records():
    assert tv.pin_glossary("您平时有没有定期体检", "insurance") == "您平时有没有定期体检"
    assert tv.pin_glossary("我们会定期给您发投后报告", "stocks") == "我们会定期给您发投后报告"
    words = tv.address_words("45-55", "male")
    fake = FakeMT({"bác平时有没有定期体检": "Anh có đi khám sức khỏe định kỳ không?"})
    assert tv.mt_message(fake, "m", 25, "assistant", "您平时有没有定期体检", words, tv.Meter(), "insurance")[1] == []


def test_premium_waiver_is_not_left_as_free_of_charge():
    zh = "确诊重疾后可以豁免后续保费"
    assert tv.normalize_terms("Sau khi chẩn đoán sẽ được miễn phí đóng phí bảo hiểm tiếp theo", zh) == (
        "Sau khi chẩn đoán sẽ được miễn đóng phí bảo hiểm tiếp theo")
    assert tv.normalize_terms("Miễn phí bảo hiểm cho các kỳ sau", zh) == "Miễn đóng phí bảo hiểm cho các kỳ sau"
    assert tv.normalize_terms("Có tư vấn miễn phí", "保费豁免，还有免费健康咨询") == "Có tư vấn miễn phí"  # 免费 thật → giữ


def test_readable_record_numbers_turns_splits_the_profile_and_keeps_the_raw_source():
    record = {
        "id": "r1", "category": "bank_deposits", "difficulty": "easy", "buy_propensity": 0.8, "soft_user_made_decision_turn": 3,
        "requested_length": "4", "actual_length": "4", "user_persona": next(iter(tv.GLOSSARY["personas"])),
        "scenario": {"scenario": "bank_deposits", "person_info": PERSON},
        "product": {"scope": "products", "product_info": json.dumps({"Product Information": "Rate is 2.5%."})},
        "alignment_reason": "客户想长期储蓄", "messages": [
            {"role": "user", "content": "我想存50万元"}, {"role": "assistant", "content": "您好，利率2.5%"}],
    }
    fake = FakeMT({"tôi想存500,000 tệ": "Tôi muốn gửi 500.000 tệ.", "Chào anh， lãi suất 2.5%": "Chào anh, lãi suất 2,5%."})
    vi = tv.to_vi_record(record, tv.translate_record_mt(fake, "m", record, tv.Meter()), "m")
    r = tv.readable_record(vi)
    assert list(r)[:7] == ["id", "category", "difficulty", "buy_propensity", "decision_turn", "num_messages", "customer"]
    assert r["conversation"][1] == {"turn": 2, "role": "assistant", "speaker": "Sale", "content": "Chào anh, lãi suất 2,5%."}
    assert r["customer"]["basic_info"]["age_group"] == "45-55" and "pain_points" in r["customer"]
    assert isinstance(r["product"]["info"], dict) and r["source"]["person_info"] == vi["scenario"]["person_info"]
    assert list(r)[-1] == "system_prompts" and r["system_prompts"]["customer"] == vi["user_system_prompt"]
