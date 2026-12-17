"""m56 — phiếu nhận mẫu đủ trường BM 7.1.01, quay lại bước trước, sổ nhận mẫu BM 6.4/07."""
import uuid

import pytest

from app.tests.conftest import requires_db

pytestmark = requires_db

_BASE = "/api/v1/intakes"

_FULL = {
    "sample_type": "Hạt giống",
    "description": "Đóng gói kín, bảo quản nhiệt độ phòng",
    "form_options": {
        "method_by": ["ribe"], "subcontract": "not_required",
        "result_languages": ["vi", "en"], "result_fax": False,
        "return_methods": ["email", "direct"], "return_sample": True,
    },
    "invoice_info": "Công ty TNHH Thử Nghiệm — MST 0101",
    "mail_address": "Lô 30, Lâm Đồng",
    "recipient_info": "Chị Nữ — 0918",
    "fee_amount": "2.160.000",
    "advance_amount": "660,000",
    "sample_lines": [
        {"sample_name": "KG121 (2257)", "quantity": 1, "tests": "ToMMV", "method": "RT-PCR"},
        {"sample_name": "KG134 (2258)", "quantity": 1, "tests": "ToMMV"},
        {"sample_name": "   "},  # dòng trống trên form — bỏ qua, không lỗi
    ],
}


def _create(client, **extra):
    body = {"code": f"T{uuid.uuid4().hex[:8]}", "customer_name": "Công ty Thử Nghiệm", **_FULL, **extra}
    r = client.post(_BASE, json=body)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_luu_du_truong_bm_7_1_01(client, as_role):
    as_role("reception")
    d = _create(client)
    assert d["sample_type"] == "Hạt giống"
    assert [ln["sample_name"] for ln in d["sample_lines"]] == ["KG121 (2257)", "KG134 (2258)"]
    assert d["sample_lines"][0]["method"] == "RT-PCR"
    assert d["form_options"]["return_methods"] == ["email", "direct"]
    assert (d["fee_amount"], d["advance_amount"], d["remaining_amount"]) == ("2160000", "660000", "1500000")
    # Hai cột cũ đồng bộ theo ô tick đầu tiên — phiếu kết quả m46 đang đọc chúng.
    assert (d["result_language"], d["return_method"]) == ("vi", "email")

    # Sửa: gửi cả bảng mẫu → thay toàn bộ
    r = client.patch(f"{_BASE}/{d['id']}", json={
        "sample_lines": [{"sample_name": "Mẫu A", "tests": "pH"}], "fee_amount": "abc",
    })
    assert r.status_code == 400  # lệ phí không phải số
    r = client.patch(f"{_BASE}/{d['id']}", json={"sample_lines": [{"sample_name": "Mẫu A", "tests": "pH"}]})
    assert r.status_code == 200, r.text
    assert [ln["sample_name"] for ln in r.json()["data"]["sample_lines"]] == ["Mẫu A"]


def test_quay_lai_buoc_truoc_de_sua_phieu_da_dong(client, as_role):
    as_role("reception")
    d = _create(client)
    url = f"{_BASE}/{d['id']}"
    assert client.get(url).json()["data"]["previous_status"] is None
    assert client.post(f"{url}/revert", json={"reason": "thử lùi"}).status_code == 409

    assert client.post(f"{url}/status", json={"status": "quoted"}).status_code == 200
    assert client.post(f"{url}/status", json={"status": "cancelled"}).status_code == 200
    # Phiếu đã đóng: khoá cả bảng mẫu lẫn trường mới
    assert client.patch(url, json={"sample_type": "Mẫu đất"}).status_code == 409
    assert client.patch(url, json={"sample_lines": []}).status_code == 409
    assert client.get(url).json()["data"]["previous_status"] == "quoted"

    assert client.post(f"{url}/revert", json={"reason": ""}).status_code in (400, 422)
    r = client.post(f"{url}/revert", json={"reason": "Huỷ nhầm phiếu"})
    assert r.status_code == 200, r.text
    d2 = r.json()["data"]
    assert d2["status"] == "quoted" and d2["previous_status"] == "received"
    assert "Huỷ nhầm phiếu" in d2["note"]
    assert client.patch(url, json={"sample_type": "Mẫu đất"}).json()["data"]["sample_type"] == "Mẫu đất"

    # Vai trò không quyết định không được lùi bước
    as_role("staff")
    assert client.post(f"{url}/revert", json={"reason": "thử"}).status_code == 403


def test_xuat_so_nhan_mau_pdf(client, as_role):
    as_role("reception")
    _create(client)
    r = client.get(f"{_BASE}/register.pdf", params={"date_from": "2000-01-01"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF" and len(r.content) > 2000
    assert client.get(f"{_BASE}/register.pdf", params={
        "date_from": "2026-02-01", "date_to": "2026-01-01",
    }).status_code == 400

    as_role("staff")  # khối lab bị che PII → không xuất sổ
    assert client.get(f"{_BASE}/register.pdf").status_code == 403


def test_sub_rows_phieu_cu_lay_tu_chi_tieu_da_chuyen():
    """Phiếu trước m56 không có dòng mẫu: gom chỉ tiêu đã chuyển theo tên mẫu."""
    from types import SimpleNamespace as NS

    from app.services.intake_register_pdf import _sub_rows

    it = NS(sample_type=None, description="Mẫu đất")
    ds = [NS(sample_name="Đất A", chi_tieu="pH"), NS(sample_name="Đất A", chi_tieu="OM"),
          NS(sample_name=None, chi_tieu="N")]
    assert _sub_rows(it, [], ds, []) == [("Đất A", "pH, OM"), ("Mẫu đất", "N")]
    assert _sub_rows(it, [], [], []) == [("Mẫu đất", "")]


@pytest.mark.parametrize("raw,ok", [("2.160.000", "2160000"), ("1 000", "1000"), ("-5", None)])
def test_tien_go_tay(raw, ok):
    from app.core.exceptions import AppException
    from app.services.intake_form_service import _money

    if ok is None:
        with pytest.raises(AppException):
            _money(raw, "Lệ phí")
    else:
        assert str(_money(raw, "Lệ phí")) == ok


def test_phieu_da_tra_ket_qua_quay_lai_de_sua(client, as_role, db):
    """Ảnh 3 của yêu cầu: phiếu 'Đã trả kết quả' phải mở lại được để sửa."""
    from app.models.sample_flow import SampleIntake

    as_role("reception")
    d = _create(client)
    url = f"{_BASE}/{d['id']}"
    it = db.get(SampleIntake, uuid.UUID(d["id"]))
    it.status = "completed"  # đường thật cần phiếu kết quả đã phát hành (BR-08)
    db.commit()

    assert client.patch(url, json={"sample_type": "Mẫu đất"}).status_code == 409
    assert client.get(url).json()["data"]["previous_status"] == "dispatched"
    r = client.post(f"{url}/revert", json={"reason": "Ghi sai tên mẫu trên phiếu"})
    assert r.status_code == 200, r.text
    # Đã chuyển lab mà khách chưa trả tiền, chưa báo giá → bước trước là 'received'
    assert r.json()["data"]["previous_status"] == "received"
    assert client.patch(url, json={"sample_type": "Mẫu đất"}).status_code == 200
