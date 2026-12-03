"""Extract bounded XLSX tables for rubric import; never evaluate spreadsheet formulas."""

import io
import re
from contextlib import contextmanager
from decimal import Decimal
from zipfile import ZipFile

from defusedxml.ElementTree import iterparse
from openpyxl import load_workbook
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string

from backend.services.admin import InvalidInputError

MAX_BYTES = 10 * 1024 * 1024
MAX_UNPACKED_BYTES = 20 * 1024 * 1024
MAX_SHEETS = 20
MAX_ROWS = 2000
MAX_COLUMNS = 50
MAX_CELLS = 50_000
MAX_TEXT = 40_000


@contextmanager
def _open_workbook(data: bytes):
    if not data or len(data) > MAX_BYTES:
        raise InvalidInputError("File rỗng hoặc vượt 10 MB")
    try:
        # Check actual cell coordinates before openpyxl allocates rows; worksheet dimensions can be wrong.
        with ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > 1000 or sum(f.file_size for f in files) > MAX_UNPACKED_BYTES:
                raise InvalidInputError("Excel quá lớn sau giải nén; hãy tách phần tiêu chí đánh giá")
            if any(f.filename.lower().endswith("vbaproject.bin") for f in files):
                raise InvalidInputError("Excel có macro; hãy lưu bản .xlsx không chứa macro")
            cells = 0
            for file in files:
                if not file.filename.endswith(".xml"):
                    continue
                with archive.open(file) as stream:
                    for _, element in iterparse(stream, events=("end",)):
                        tag = element.tag.removeprefix("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}")
                        if tag == "row" and int(element.get("r", "0")) > MAX_ROWS:
                            raise InvalidInputError("Excel tối đa 2.000 dòng và 50 cột mỗi sheet; hãy chia nhỏ")
                        if tag == "c":
                            cells += 1
                            column, row = coordinate_from_string(element.attrib["r"])
                            if row > MAX_ROWS or column_index_from_string(column) > MAX_COLUMNS or cells > MAX_CELLS:
                                raise InvalidInputError("Excel tối đa 2.000 dòng/50 cột mỗi sheet và 50.000 ô; hãy chia nhỏ")
                        element.clear()
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            if len(workbook.sheetnames) > MAX_SHEETS:
                raise InvalidInputError("Excel tối đa 20 sheet; hãy tách phần tiêu chí đánh giá")
            yield workbook
        finally:
            workbook.close()
    except InvalidInputError:
        raise
    except Exception as exc:
        raise InvalidInputError("Không đọc được Excel; hãy dùng file .xlsx hợp lệ, không mã hóa hoặc đặt mật khẩu") from exc


def inspect_excel(data: bytes) -> list[dict]:
    """Return sheet metadata only; no AI call or spreadsheet contents in this response."""
    with _open_workbook(data) as workbook:
        result = []
        for sheet in workbook.worksheets:
            sheet.reset_dimensions()
            rows, columns, formulas = 0, 0, 0
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value is not None and str(cell.value).strip():
                        rows, columns = max(rows, cell.row), max(columns, cell.column)
                        formulas += cell.data_type == "f"
            result.append({"name": sheet.title, "rows": rows, "columns": columns,
                           "formula_count": formulas, "hidden": sheet.sheet_state != "visible"})
        return result


def extract_excel(data: bytes, sheet_names: list[str] | None = None) -> str:
    with _open_workbook(data) as workbook:
        available = {sheet.title for sheet in workbook.worksheets}
        if sheet_names is not None and (not sheet_names or len(sheet_names) != len(set(sheet_names))
                                       or not set(sheet_names) <= available):
            raise InvalidInputError("Hãy chọn ít nhất một tab có trong file Excel, không chọn trùng")
        lines, length, populated = [], 0, False
        for sheet in workbook.worksheets:
            if sheet_names is not None and sheet.title not in sheet_names:
                continue
            header = f"## Sheet: {sheet.title}" + (" (ẩn)" if sheet.sheet_state != "visible" else "")
            lines.append(header)
            length += len(header) + 1
            sheet.reset_dimensions()
            for row in sheet.iter_rows():
                values = []
                for cell in row:
                    if cell.value is None or not str(cell.value).strip():
                        continue
                    if cell.data_type == "f":
                        raise InvalidInputError(
                            f"Excel có công thức tại sheet {sheet.title}, ô {cell.coordinate}; "
                            "hãy sao chép và Dán đặc biệt → Giá trị (Paste Values) trước khi tải")
                    if cell.data_type == "e":
                        raise InvalidInputError(f"Excel có ô lỗi tại sheet {sheet.title}, ô {cell.coordinate}; hãy sửa trước khi tải")
                    value = str(cell.value)
                    number_format = re.sub(r'"[^"]*"|\\.', "", cell.number_format)
                    if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool) and "%" in number_format:
                        value = f"{(Decimal(str(cell.value)) * 100).normalize():f}%"
                    values.append(f"{cell.coordinate}: {value}")
                if values:
                    populated = True
                    line = " | ".join(values)
                    length += len(line) + 1
                    if length > MAX_TEXT:
                        raise InvalidInputError("Nội dung rubric tối đa 40.000 ký tự; hãy tách phần tiêu chí đánh giá")
                    lines.append(line)
        text = "\n".join(lines).strip()
        if not populated or "\x00" in text:
            raise InvalidInputError("Excel không có nội dung văn bản hoặc bảng tiêu chí đọc được")
        return text
