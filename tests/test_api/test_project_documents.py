import io
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import func, select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import fact_check as fc
from backend.services import project_documents as svc
from backend.services import rag, storage
from backend.services.admin import InvalidInputError
from tests.test_api.test_admin_users import _user

API = "/api/v1/lead/documents"


@pytest.fixture
def org(db, monkeypatch, tmp_path, memory_storage):
    tenant, other = uuid4().hex, uuid4().hex
    db.add_all([m.Tenant(id=tenant, name="T"), m.Tenant(id=other, name="O")])
    db.flush()
    lead, headers = _user(db, tenant, "lead", "lead")
    _, trainee = _user(db, tenant, "trainee", "sale")
    _, outsider = _user(db, other, "lead", "other")
    db.add_all([m.Project(tenant_id=tenant, id="P1", name="Dự án một"),
                m.Project(tenant_id=other, id="P2", name="Dự án ngoài")])
    team = m.Team(tenant_id=tenant, name="Nhóm", lead_id=lead.id)
    db.add(team)
    db.flush()
    db.add(m.TeamProject(tenant_id=tenant, team_id=team.id, project_id="P1"))
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    jobs = []
    monkeypatch.setattr(svc, "POOL", SimpleNamespace(submit=lambda fn, *args: jobs.append((fn, args))))

    @contextmanager
    def session():
        yield db

    monkeypatch.setattr(svc, "get_sessionmaker", lambda: session)
    monkeypatch.setattr("backend.services.platform_jobs.get_sessionmaker", lambda: session)
    monkeypatch.setattr("backend.db.base.get_sessionmaker", lambda: session)
    monkeypatch.setattr(rag, "embed_texts", lambda texts: [[0.01] * 1024 for _ in texts])
    yield SimpleNamespace(db=db, lead=lead, headers=headers, trainee=trainee, outsider=outsider, jobs=jobs, outsider_tenant=other,
                          store=memory_storage, tmp=tmp_path)
    app.dependency_overrides.clear()


def payload(**changes):
    return {"project_id": "P1", "title": "Chính sách", "version": "v2", "kind": "sales_policy",
            "effective_from": "2026-01-01", "effective_to": "2026-12-31",
            "content": "Thanh toán 95% trong 15 ngày được giảm 8%.", **changes}


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["company_admin", "lead"])
async def test_storage_limit_is_429_and_never_reports_saved(client, org, monkeypatch, role):
    from backend.services.platform_usage import QuotaError
    headers, path = org.headers, API
    if role == "company_admin":
        _, headers = _user(org.db, org.lead.tenant_id, role, "companyadmin")
        path = "/api/v1/admin/documents"
    def exhausted(*args, **kwargs):
        raise QuotaError("Đã hết dung lượng lưu trữ của công ty")
    monkeypatch.setattr(org.store, "put", exhausted)
    preview = await client.post(path + "/preview", headers=headers,
        files={"file": ("policy.md", payload()["content"].encode(), "text/markdown")})
    assert preview.status_code == 429 and "dung lượng" in preview.json()["detail"]
    save = await client.post(path, headers=headers, json=payload())
    assert save.status_code == 429 and "dung lượng" in save.json()["detail"]
    assert not org.jobs and not org.store.objects


@pytest.mark.asyncio
async def test_preview_save_background_source_and_fact_check_use_same_content(client, org, monkeypatch):
    preview = await client.post(API + "/preview", headers=org.headers,
                                files={"file": ("policy.md", payload()["content"].encode(), "text/markdown")})
    assert preview.status_code == 200
    created = await client.post(API, headers=org.headers, json=payload(content=preview.json()["content"]))
    assert created.status_code == 202, created.text
    doc = created.json()
    assert doc["index_status"] == "processing" and doc["chunk_count"] == 0
    source = await client.get(API + "/source/P1?on=2026-10-02", headers=org.headers)
    assert source.json()["documents"] == {}
    assert len(org.jobs) == 1
    fn, args = org.jobs.pop()
    fn(*args)
    catalog = (await client.get(API, headers=org.headers)).json()
    saved = catalog["documents"][0]
    assert saved["index_status"] == "ready" and saved["chunk_count"] == 1
    source = (await client.get(API + f"/source/P1?ids={doc['id']}&on=2026-10-02", headers=org.headers)).json()
    assert catalog["projects"][0]["studio_id"] == source["studio_id"]
    assert "giảm 8%" in next(iter(source["documents"].values()))
    from src.scenario import store

    monkeypatch.setattr(store, "PROJECTS", org.tmp / "studio-test")
    store.save_project(source["studio_id"], source["title"], source["documents"])
    assert store.load_project(source["studio_id"])["documents"] == source["documents"]
    chunk = org.db.scalar(select(m.DocChunk).where(m.DocChunk.tenant_id == org.lead.tenant_id))
    assert " ".join(chunk.content.split()) in " ".join(next(iter(source["documents"].values())).split())
    assert org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.lead.tenant_id)) is not None

    # Run real RAG SQL in this rollback-only transaction; only the model is mocked.
    from psycopg.rows import dict_row

    @contextmanager
    def connection(*args, **kwargs):
        raw = org.db.connection().connection.driver_connection
        yield SimpleNamespace(execute=lambda sql, values: raw.cursor(row_factory=dict_row).execute(sql, values))

    monkeypatch.setattr(rag.psycopg, "connect", connection)
    monkeypatch.setattr(fc, "get_settings", lambda: SimpleNamespace(llm_provider="gemini"))
    monkeypatch.setattr(fc, "gemini_decide", lambda system, prompt: fc.Decision(
        verdict="INCORRECT", chunk_id=chunk.id, explanation="Tài liệu ghi 8%, không phải 10%."))
    check = fc.fact_check(org.lead.tenant_id, "P1", date(2026, 10, 2), "Giảm 10%")
    assert check["verdict"] == "INCORRECT" and check["chunk_id"] == chunk.id
    assert check["evidence_quote"] == chunk.content


@pytest.mark.asyncio
async def test_permissions_validation_and_date_selection(client, org):
    assert (await client.get(API)).status_code == 401
    assert (await client.get(API, headers=org.trainee)).status_code == 403
    assert (await client.post(API, headers=org.outsider, json=payload())).status_code == 404
    for changes in ({"tenant_id": "other"}, {"effective_to": "2025-01-01"},
                    {"title": "bad\nmetadata"}, {"content": "  "}, {"content": "# Only a heading"}):
        assert (await client.post(API, headers=org.headers, json=payload(**changes))).status_code == 422
    doc = (await client.post(API, headers=org.headers, json=payload(title="x" * 200, version="v" * 200))).json()
    assert (await client.get(API + f"/P1/{doc['id']}", headers=org.outsider)).status_code == 404
    fn, args = org.jobs.pop()
    fn(*args)
    source = (await client.get(API + "/source/P1?on=2026-10-02", headers=org.headers)).json()
    assert all(len(name) < 100 and name.endswith(".txt") for name in source["documents"])
    assert (await client.get(API + f"/source/P1?ids={doc['id']}&on=2027-01-01", headers=org.headers)).status_code == 422
    assert (await client.get(API + "/source/P2", headers=org.headers)).status_code == 404


@pytest.mark.asyncio
async def test_index_failure_retry_and_restart_status(client, org, monkeypatch):
    doc = (await client.post(API, headers=org.headers, json=payload())).json()
    fn, args = org.jobs.pop()
    with monkeypatch.context() as patch:
        patch.setattr(rag, "embed_texts", lambda texts: (_ for _ in ()).throw(RuntimeError("offline")))
        fn(*args)
    catalog = (await client.get(API, headers=org.headers)).json()
    assert catalog["documents"][0]["index_status"] == "error"
    assert not org.db.scalars(select(m.DocChunk).where(m.DocChunk.tenant_id == org.lead.tenant_id)).all()
    url = API + f"/P1/{doc['id']}/retry"
    assert (await client.post(url, headers=org.headers)).status_code == 202
    assert (await client.post(url, headers=org.headers)).status_code == 409
    svc.recover_interrupted()
    assert (await client.get(API, headers=org.headers)).json()["documents"][0]["index_status"] == "processing"
    from datetime import UTC, datetime, timedelta

    from backend.services.platform_jobs import recover
    job = org.db.scalar(select(m.PlatformJob).where(m.PlatformJob.tenant_id == org.lead.tenant_id,
        m.PlatformJob.status == "queued"))
    job.status, job.lease_until = "running", datetime.now(UTC) - timedelta(minutes=1)
    org.db.commit()
    recover()
    assert (await client.get(API, headers=org.headers)).json()["documents"][0]["index_status"] == "error"
    org.jobs.clear()
    assert (await client.post(url, headers=org.headers)).status_code == 202
    fn, args = org.jobs.pop()
    fn(*args)
    assert (await client.get(API, headers=org.headers)).json()["documents"][0]["index_status"] == "ready"


def pdf_bytes(text=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    if text:
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 100 Td (Policy: discount 8 percent.) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_pdf_text_and_invalid_scan_binary_size_are_handled():
    assert "discount 8 percent" in svc.extract_text("policy.pdf", pdf_bytes(True))
    assert svc.extract_text("policy.txt", b"\xef\xbb\xbfhello") == "hello"
    for filename, data in [("scan.pdf", pdf_bytes()), ("fake.pdf", b"not a pdf"),
                           ("doc.docx", b"text"), ("file.txt", b"\x00"),
                           ("long.txt", b"a" * (svc.MAX_BYTES + 1))]:
        with pytest.raises(InvalidInputError):
            svc.extract_text(filename, data)


@pytest.mark.asyncio
async def test_uploaded_studio_namespaces_are_protected_on_direct_legacy_api(client, org, monkeypatch):
    for key in ("u-foreign-project", ".u-foreign-project", "_u-foreign-project", "!u-foreign-project"):
        for path in (f"/build/jobs/{key}", f"/store/projects/{key}", f"/store/projects/{key}/trees/v1"):
            assert (await client.get("/api/scenario" + path)).status_code == 404
        assert (await client.post("/api/scenario/extract", json={"project_id": key, "document": "a" * 60})).status_code == 404
    source = (await client.get(API + "/source/P1", headers=org.headers)).json()
    url = "/api/scenario/build/jobs/" + source["studio_id"]
    assert (await client.get(url, headers=org.headers)).status_code == 200
    assert (await client.get(url, headers=org.outsider)).status_code == 404
    assert (await client.get(url, headers=org.trainee)).status_code == 404
    from src.scenario import store

    monkeypatch.setattr(store, "PROJECTS", org.tmp / "studio-test")
    for key in ("demo", "u-foreign-project", source["studio_id"]):
        store.save_project(key, key)
    listing = "/api/scenario/store/projects"
    assert {p["id"] for p in (await client.get(listing)).json()["projects"]} == {"demo"}
    assert {p["id"] for p in (await client.get(listing, headers=org.headers)).json()["projects"]} == {"demo", source["studio_id"]}


@pytest.mark.asyncio
async def test_original_file_is_kept_downloadable_and_removed_with_document(client, org):
    raw = "Chính sách: giảm 8%.".encode()
    preview = (await client.post(API + "/preview", headers=org.headers,
                                 files={"file": ("chính sách.md", raw, "text/markdown")})).json()
    staged = storage.key_for("staging", org.lead.tenant_id, preview["upload_id"])
    assert org.store.get(staged) == raw
    # Mã tải lên của tenant khác không đọc được: khoá luôn gắn hash tenant của người gọi.
    foreign = (await client.post(API + "/preview", headers=org.outsider,
                                 files={"file": ("x.md", b"foreign", "text/markdown")})).json()["upload_id"]
    assert (await client.post(API, headers=org.headers, json=payload(upload_id=foreign))).status_code == 422
    assert (await client.post(API, headers=org.headers, json=payload(upload_id="../x.md"))).status_code == 422

    doc = (await client.post(API, headers=org.headers,
                             json=payload(content=preview["content"], upload_id=preview["upload_id"]))).json()
    assert doc["has_original"] is True and doc["source_path"].startswith("uploads/")
    with pytest.raises(storage.ObjectNotFoundError):
        org.store.get(staged)  # vùng tạm đã dọn sau khi lưu
    row = org.db.get(m.Document, (org.lead.tenant_id, "P1", doc["id"]))
    assert org.store.get(row.original_path) == raw
    assert "giảm 8%" in org.store.get(row.source_path).decode()

    url = API + f"/P1/{doc['id']}/original"
    res = await client.get(url, headers=org.headers)
    assert res.status_code == 200 and res.content == raw
    # Mặc định xem ngay trên trình duyệt; markdown trả dạng văn bản thường để trình duyệt hiển thị được.
    assert res.headers["content-disposition"].startswith("inline;")
    assert res.headers["content-type"] == "text/plain; charset=utf-8"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "filename*=UTF-8''Ch%C3%ADnh%20s%C3%A1ch%20%28v2%29.md" in res.headers["content-disposition"]
    saved = await client.get(url + "?download=1", headers=org.headers)
    assert saved.status_code == 200 and saved.content == raw
    assert saved.headers["content-disposition"].startswith("attachment;")
    assert saved.headers["content-type"].startswith("text/markdown")
    assert (await client.get(url, headers=org.outsider)).status_code == 404
    assert (await client.get(url, headers=org.trainee)).status_code == 403
    plain = (await client.post(API, headers=org.headers, json=payload())).json()
    assert plain["has_original"] is False
    assert (await client.get(API + f"/P1/{plain['id']}/original", headers=org.headers)).status_code == 404

    from backend.services import admin
    admin.delete_document(org.db, org.lead, "P1", doc["id"])
    for key in (row.source_path, row.original_path):
        with pytest.raises(storage.ObjectNotFoundError):
            org.store.get(key)


@pytest.mark.asyncio
async def test_storage_outage_is_reported_without_losing_indexed_documents(client, org, monkeypatch):
    doc = (await client.post(API, headers=org.headers, json=payload())).json()
    fn, args = org.jobs.pop()
    fn(*args)

    class Down:
        def __getattr__(self, name):
            def fail(*args, **kwargs):
                raise storage.StorageUnavailableError("down")
            return fail

    monkeypatch.setattr(storage, "get_storage", lambda: Down())
    res = await client.post(API + "/preview", headers=org.headers,
                            files={"file": ("policy.md", b"text", "text/markdown")})
    assert res.status_code == 503
    assert (await client.post(API, headers=org.headers, json=payload())).status_code == 503
    assert (await client.get(API + f"/P1/{doc['id']}", headers=org.headers)).status_code == 503
    catalog = (await client.get(API, headers=org.headers)).json()
    assert [d["index_status"] for d in catalog["documents"]] == ["ready"]
    # Kho tắt khi worker đọc file: báo lỗi kho lưu trữ, không đổ cho dịch vụ embedding.
    stuck = org.db.get(m.Document, (org.lead.tenant_id, "P1", doc["id"]))
    stuck.index_status = "processing"
    org.db.commit()
    svc.index_document(org.lead.tenant_id, "P1", doc["id"])
    assert "kho lưu trữ" in org.db.get(m.Document, (org.lead.tenant_id, "P1", doc["id"])).index_error


@pytest.mark.asyncio
async def test_company_admin_uploads_into_own_company_with_original(client, org):
    admin_api = "/api/v1/admin/documents"
    company_admin, scoped = _user(org.db, org.lead.tenant_id, "company_admin", "quantri")
    raw = b"Bang gia: 50 trieu/m2."
    preview = await client.post(admin_api + "/preview", headers=scoped,
                                files={"file": ("bang-gia.txt", raw, "text/plain")})
    assert preview.status_code == 200, preview.text
    created = await client.post(admin_api, headers=scoped,
                                json=payload(kind="price_list", content=preview.json()["content"],
                                             upload_id=preview.json()["upload_id"]))
    assert created.status_code == 202, created.text
    doc = created.json()
    assert doc["has_original"] and doc["index_status"] == "processing" and len(org.jobs) == 1
    row = org.db.get(m.Document, (org.lead.tenant_id, "P1", doc["id"]))
    assert row.uploaded_by == company_admin.id
    assert row.source_path.startswith(f"uploads/{storage.tenant_hash(org.lead.tenant_id)}/")
    res = await client.get(admin_api + f"/P1/{doc['id']}/original", headers=scoped)
    assert res.status_code == 200 and res.content == raw
    assert res.headers["content-disposition"].startswith("inline;")
    res = await client.get(admin_api + f"/P1/{doc['id']}/original?download=1", headers=scoped)
    assert res.headers["content-disposition"].startswith("attachment;")
    # Lead, sale và quản trị hệ thống không dùng API quản trị công ty; header công ty không mở được quyền.
    _, platform = _user(org.db, org.outsider_tenant, "admin", "platform")
    for headers in (org.headers, org.trainee, platform, {**platform, "X-Tenant-ID": org.lead.tenant_id}):
        assert (await client.post(admin_api, headers=headers, json=payload())).status_code == 403
    # Quản trị công ty khác chỉ thấy công ty của mình: không đọc được file gốc của công ty này.
    _, other_admin = _user(org.db, org.outsider_tenant, "company_admin", "quantri2")
    assert (await client.get(admin_api + f"/P1/{doc['id']}/original", headers=other_admin)).status_code == 404


PRICE = ("# BẢNG GIÁ DỰ ÁN MỘT\n\nMã căn A-01, diện tích thông thủy 70 m², giá bán 3,2 tỷ, đã gồm VAT.\n\n"
         "Căn góc 2 phòng ngủ, bàn giao quý 4 năm 2027.")
LEGAL = ("# HỒ SƠ DỰ ÁN\n\nDự án đã có giấy phép xây dựng, quy hoạch 1/500 được phê duyệt và bảo lãnh ngân hàng.\n\n"
         "Sổ hồng dự kiến cấp cho căn hộ sau khi bàn giao 12 tháng.")
RECIPE = ("Trộn 500g bột mì với 300ml nước ấm, thêm men nở và muối.\n\n"
          "Ủ bột 2 giờ rồi nướng ở 220 độ trong 25 phút cho vỏ giòn.")


@pytest.mark.asyncio
async def test_preview_suggests_a_kind_and_warns_about_unrelated_or_wrong_project_files(client, org):
    async def insights(name, text, project="P1"):
        res = await client.post(API + f"/preview?project_id={project}", headers=org.headers,
                                files={"file": (name, text.encode(), "text/markdown")})
        return res

    found = (await insights("bang-gia.md", PRICE)).json()["insights"]
    assert found["suggested_kind"] == "price_list" and found["confidence"] == "high" and found["signals"]
    assert found["relevance"] == {"status": "related", "reasons": []}
    assert (await insights("banh-mi.md", RECIPE)).json()["insights"]["relevance"]["status"] == "unrelated"
    # Tài liệu nhắc dự án khác trong cùng công ty, không nhắc dự án đang chọn → có thể chọn nhầm dự án
    org.db.add(m.Project(tenant_id=org.lead.tenant_id, id="SUNRISE", name="Sunrise Residence"))
    org.db.commit()
    wrong = (await insights("bang-gia.md", PRICE.replace("DỰ ÁN MỘT", "SUNRISE RESIDENCE"))).json()["insights"]
    assert wrong["relevance"]["status"] == "check" and "Sunrise Residence" in wrong["relevance"]["reasons"][0]
    # Dự án của công ty khác: không lộ, không dùng làm ngữ cảnh
    assert (await insights("bang-gia.md", PRICE, project="P2")).status_code == 404


@pytest.mark.asyncio
async def test_review_lists_missing_required_kinds_wrong_kinds_and_unrelated_documents(client, org):
    ids = []
    for body in (payload(title="Bảng giá", kind="price_list", content=PRICE),
                 payload(title="Hồ sơ dự án", kind="other", content=LEGAL),     # nội dung pháp lý nhưng gán «Khác»
                 payload(title="Ghi chú", kind="reference", content=RECIPE)):
        res = await client.post(API, headers=org.headers, json=body)
        assert res.status_code == 202, res.text
        ids.append(res.json()["id"])
    pending = (await client.get(API + "/review/P1?on=2026-06-01", headers=org.headers)).json()
    assert all(d["insights"] is None for d in pending["documents"])  # chưa lập chỉ mục xong thì chưa soát
    while org.jobs:
        fn, args = org.jobs.pop()
        fn(*args)
    review = (await client.get(API + "/review/P1?on=2026-06-01", headers=org.headers)).json()
    assert review["coverage"]["missing_required"] == ["sales_policy", "legal"]
    assert review["coverage"]["missing_recommended"] == ["loan_policy", "process"]
    # Pháp lý có trong tài liệu gán nhầm «Khác»: báo «có thể đã có» thay vì im lặng báo thiếu
    assert review["coverage"]["possibly_mislabeled"] == {"legal": [ids[1]]}
    found = {d["id"]: d["insights"] for d in review["documents"]}
    assert found[ids[0]]["suggested_kind"] == "price_list" and not found[ids[0]]["kind_mismatch"]
    assert found[ids[1]]["suggested_kind"] == "legal" and found[ids[1]]["kind_mismatch"]
    assert found[ids[2]]["relevance"]["status"] == "unrelated"
    # Hết hiệu lực vào ngày chọn → loại đó tính là thiếu
    later = (await client.get(API + "/review/P1?on=2027-06-01", headers=org.headers)).json()["coverage"]
    assert later["missing_required"] == ["price_list", "sales_policy", "legal"] and later["expired_only"] == ["price_list"]
    assert (await client.get(API + "/review/P1", headers=org.trainee)).status_code == 403
    assert (await client.get(API + "/review/P1", headers=org.outsider)).status_code == 404
    assert (await client.get(API + "/review/P2", headers=org.headers)).status_code == 404
    assert review["product"]["type"] == "real_estate" and review["product"]["source"] == "auto"


CAR_PRICE = ("# BẢNG GIÁ XE THÁNG 10\n\nMẫu xe sedan bản 1.5 AT giá niêm yết 589 triệu, giá lăn bánh 672 triệu đã gồm "
             "phí trước bạ và biển số.\n\nPhiên bản 1.5 CVT giá đề xuất 629 triệu. Ô tô giao xe trong 7 ngày.")


@pytest.mark.asyncio
async def test_product_type_follows_the_project_and_the_lead_can_correct_it(client, org):
    # Dự án chưa có tài liệu: gợi ý theo chính file đang nạp (bảng giá xe), không mặc định bất động sản
    found = (await client.post(API + "/preview?project_id=P1", headers=org.headers,
                               files={"file": ("bang-gia-xe.md", CAR_PRICE.encode(), "text/markdown")})).json()["insights"]
    assert found["product"] == "vehicle" and found["suggested_kind"] == "price_list"
    assert found["relevance"] == {"status": "related", "reasons": []}
    saved = await client.post(API, headers=org.headers, json=payload(title="Bảng giá xe", kind="price_list",
                                                                     content=CAR_PRICE))
    assert saved.status_code == 202, saved.text
    while org.jobs:
        fn, args = org.jobs.pop()
        fn(*args)

    async def review():
        return (await client.get(API + "/review/P1?on=2026-06-01", headers=org.headers)).json()

    got = await review()
    assert got["product"]["type"] == "vehicle" and got["product"]["source"] == "auto" and got["product"]["signals"]
    assert got["coverage"]["required"] == ["price_list", "sales_policy", "specs"]
    assert got["coverage"]["missing_required"] == ["sales_policy", "specs"]

    # Lead thấy tự nhận sai (dự án thật ra bán căn hộ): bảng giá xe không còn tính, loại bắt buộc theo bất động sản
    fixed = await client.post(API + "/product/P1", headers=org.headers, json={"product_type": "real_estate"})
    assert fixed.status_code == 200 and fixed.json() == {"type": "real_estate", "source": "lead", "signals": []}
    got = await review()
    assert got["product"]["source"] == "lead" and got["coverage"]["required"] == ["price_list", "sales_policy", "legal"]
    assert got["coverage"]["unconfirmed"] == {"price_list": [saved.json()["id"]]}
    # Trả về tự nhận
    back = await client.post(API + "/product/P1", headers=org.headers, json={"product_type": None})
    assert back.json()["type"] == "vehicle" and back.json()["source"] == "auto"
    assert org.db.scalar(select(func.count()).select_from(m.AuditEntry).where(
        m.AuditEntry.target_type == "project", m.AuditEntry.target_id == "P1")) == 2

    bad = await client.post(API + "/product/P1", headers=org.headers, json={"product_type": "boat"})
    assert bad.status_code == 422
    forged = await client.post(API + "/product/P1", headers=org.headers, json={"product_type": None, "tenant_id": "x"})
    assert forged.status_code == 422
    assert (await client.post(API + "/product/P1", headers=org.trainee, json={"product_type": None})).status_code == 403
    assert (await client.post(API + "/product/P2", headers=org.headers, json={"product_type": None})).status_code == 404
