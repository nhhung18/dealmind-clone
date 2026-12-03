import io
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select

from backend.db import models as m
from backend.services import rubric_excel, rubrics, scoring
from backend.services.admin import InvalidInputError
from tests.test_rubrics import API, body, fake_import
from tests.test_rubrics import org as rubric_org

org = rubric_org


def workbook_bytes(configure=None):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Tiêu chí"
    sheet.append(["Tiêu chí", "Trọng số", "Thang điểm", "Mô tả"])
    sheet.append(["Lắng nghe", 0.6, "1–5", "Sale phải hỏi ngân sách."])
    sheet["B2"].number_format = "0%"
    settings = workbook.create_sheet("Cấu hình")
    settings.append(["Tổng điểm", 10])
    settings.append(["Ngưỡng đạt", 8])
    if configure:
        configure(workbook)
    output = io.BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def repack(data, transform):
    output = io.BytesIO()
    with ZipFile(io.BytesIO(data)) as source, ZipFile(output, "w", ZIP_DEFLATED) as target:
        for file in source.infolist():
            target.writestr(file.filename, transform(file.filename, source.read(file)))
    return output.getvalue()


def test_reads_sheets_percentages_zero_multiline_and_merged_cells():
    def configure(workbook):
        sheet = workbook.active
        sheet["A3"] = "Đạt / Không đạt"
        sheet["B3"] = 0
        sheet["D3"] = "Xác nhận nhu cầu\nHỏi lại để làm rõ"
        sheet.merge_cells("A4:D4")
        sheet["A4"] = "Mức điểm quan sát"
        workbook.create_sheet("Quy tắc nội bộ").append(["Giữ giới hạn cam kết"])
        workbook["Quy tắc nội bộ"].sheet_state = "hidden"
    text = rubric_excel.extract_excel(workbook_bytes(configure))
    assert "## Sheet: Tiêu chí" in text and "## Sheet: Cấu hình" in text
    assert "B2: 60%" in text and "B3: 0" in text
    assert "A2: Lắng nghe" in text and "C2: 1–5" in text
    assert "Xác nhận nhu cầu\nHỏi lại để làm rõ" in text
    assert "Mức điểm quan sát" in text and "Quy tắc nội bộ (ẩn)" in text
    assert "B1: 10" in text and "B2: 8" in text


def test_wrong_worksheet_dimension_does_not_hide_criteria():
    data = repack(workbook_bytes(), lambda name, content: content.replace(b'ref="A1:D2"', b'ref="A1:A1"')
                  if name == "xl/worksheets/sheet1.xml" else content)
    assert "Sale phải hỏi ngân sách." in rubric_excel.extract_excel(data)


def test_sheet_inspection_and_selection_exclude_other_formulas_and_employee_data():
    def configure(workbook):
        sheet = workbook.create_sheet("Theo dõi nhân viên")
        sheet.append(["Dữ liệu nhân viên không thuộc rubric", "=SUM(1,2)"])
        sheet.sheet_state = "hidden"
    data = workbook_bytes(configure)
    sheets = rubric_excel.inspect_excel(data)
    assert sheets[-1] == {"name": "Theo dõi nhân viên", "rows": 1, "columns": 2, "formula_count": 1, "hidden": True}
    assert "Dữ liệu nhân viên" not in str(sheets)
    text = rubric_excel.extract_excel(data, ["Tiêu chí", "Cấu hình"])
    assert "Sale phải hỏi ngân sách." in text and "Tổng điểm" in text
    assert "Theo dõi nhân viên" not in text and "Dữ liệu nhân viên" not in text
    with pytest.raises(InvalidInputError, match="công thức"):
        rubric_excel.extract_excel(data, ["Theo dõi nhân viên"])


@pytest.mark.parametrize("names", [[], ["không có"], ["Tiêu chí", "Tiêu chí"]])
def test_sheet_selection_must_exist_and_be_nonempty_unique(names):
    with pytest.raises(InvalidInputError, match="chọn"):
        rubric_excel.extract_excel(workbook_bytes(), names)


def test_rejects_macro_workbook_renamed_to_xlsx():
    output = io.BytesIO(workbook_bytes())
    with ZipFile(output, "a", ZIP_DEFLATED) as archive:
        archive.writestr("xl/vbaProject.bin", b"macro")
    with pytest.raises(InvalidInputError, match="macro"):
        rubric_excel.extract_excel(output.getvalue())


@pytest.mark.parametrize("value,match", [("=SUM(1,2)", "công thức"), ("#DIV/0!", "ô lỗi")])
def test_formula_or_error_is_rejected_with_location(value, match):
    def configure(workbook):
        workbook.active["B2"] = value
    with pytest.raises(InvalidInputError, match=match) as error:
        rubric_excel.extract_excel(workbook_bytes(configure))
    assert "Tiêu chí" in str(error.value) and "B2" in str(error.value)


@pytest.mark.parametrize("case", ["row", "column", "sheets", "text", "unpacked", "cells", "invalid", "empty", "size", "xml"])
def test_rejects_oversized_invalid_or_unsafe_workbooks(monkeypatch, case):
    def configure(workbook):
        if case == "row":
            workbook.active["A2001"] = "Không được bỏ qua"
        elif case == "column":
            workbook.active["AY2"] = "Không được bỏ qua"
        elif case == "sheets":
            for i in range(19):
                workbook.create_sheet(str(i))
        elif case == "text":
            workbook.active["A3"] = "x" * 25000
            workbook.active["A4"] = "x" * 25000
    data = workbook_bytes(configure)
    if case == "unpacked":
        monkeypatch.setattr(rubric_excel, "MAX_UNPACKED_BYTES", 100)
    elif case == "cells":
        monkeypatch.setattr(rubric_excel, "MAX_CELLS", 2)
    elif case == "invalid":
        data = b"This is not an XLSX file"
    elif case == "empty":
        workbook = Workbook()
        output = io.BytesIO()
        workbook.save(output)
        data = output.getvalue()
    elif case == "size":
        monkeypatch.setattr(rubric_excel, "MAX_BYTES", 10)
    elif case == "xml":
        data = repack(data, lambda name, content: content.replace(b'<worksheet ',
                     b'<!DOCTYPE worksheet [<!ENTITY test "bad">]><worksheet ', 1)
                     if name == "xl/worksheets/sheet1.xml" else content)
    with pytest.raises(InvalidInputError):
        rubric_excel.extract_excel(data)


@pytest.mark.parametrize("extension", ["xls", "xlsm", "xlsb"])
def test_legacy_excel_rejected_before_ai(extension):
    with patch.object(scoring, "chat_client") as ai, pytest.raises(InvalidInputError, match=".xlsx"):
        rubrics.import_file(SimpleNamespace(tenant_id="test"), f"rubric.{extension}", b"test")
    ai.assert_not_called()


@pytest.mark.asyncio
async def test_excel_import_endpoint_returns_unsaved_source_and_checks_role(client, org, monkeypatch):
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi ngân sách",
                                         "source_quote": "Sale phải hỏi ngân sách."}]
    fake_import(monkeypatch, proposal)
    count = org.db.scalar(select(func.count()).select_from(m.RubricVersion))
    files = {"file": ("rubric.XLSX", workbook_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    with patch.object(rubrics, "import_file", wraps=rubrics.import_file) as imported:
        denied = await client.post(f"{API}/import", files=files, headers=org.headers)
        assert denied.status_code == 403
        imported.assert_not_called()
        accepted = await client.post(f"{API}/import", files=files, headers=org.admin_headers)
    assert accepted.status_code == 200, accepted.text
    result = accepted.json()
    assert result["source"]["filename"] == "rubric.XLSX"
    assert "B2: 60%" in result["source"]["content"] and "## Sheet: Cấu hình" in result["source"]["content"]
    assert result["axes"][0]["criteria"][0]["source_quote"] == "Sale phải hỏi ngân sách."
    assert org.db.scalar(select(func.count()).select_from(m.RubricVersion)) == count
    with patch.object(scoring, "chat_client") as ai:
        invalid = await client.post(f"{API}/import", files={"file": ("bad.xlsx", b"invalid")}, headers=org.admin_headers)
        assert invalid.status_code == 422
        ai.assert_not_called()


@pytest.mark.asyncio
async def test_sheet_preview_never_calls_ai_and_import_only_sends_selected_sheets(client, org, monkeypatch):
    def configure(workbook):
        workbook.create_sheet("Phiếu chấm mẫu").append(["Nhân viên", "=SUM(1,2)"])
    files = {"file": ("rubric.xlsx", workbook_bytes(configure))}
    with patch.object(scoring, "chat_client") as ai:
        denied = await client.post(f"{API}/import/sheets", files=files, headers=org.headers)
        assert denied.status_code == 403
        preview = await client.post(f"{API}/import/sheets", files=files, headers=org.admin_headers)
        assert preview.status_code == 200, preview.text
        assert preview.json()[-1]["formula_count"] == 1
        assert len(preview.json()) == 3
        bad = await client.post(f"{API}/import/sheets", files={"file": ("a.txt", b"text")}, headers=org.admin_headers)
        assert bad.status_code == 422
        ai.assert_not_called()
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None}
    fake_import(monkeypatch, proposal)
    count = org.db.scalar(select(func.count()).select_from(m.RubricVersion))
    accepted = await client.post(f"{API}/import", files=files, data={"sheet_names": ["Tiêu chí", "Cấu hình"]},
                                headers=org.admin_headers)
    assert accepted.status_code == 200, accepted.text
    source = accepted.json()["source"]["content"]
    assert "Phiếu chấm mẫu" not in source and "Nhân viên" not in source
    assert "Tiêu chí" in source and "Cấu hình" in source
    assert org.db.scalar(select(func.count()).select_from(m.RubricVersion)) == count
    with patch.object(scoring, "chat_client") as ai:
        bad = await client.post(f"{API}/import", files=files, data={"sheet_names": ["không có"]}, headers=org.admin_headers)
        assert bad.status_code == 422
        ai.assert_not_called()
