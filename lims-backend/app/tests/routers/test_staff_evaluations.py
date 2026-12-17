"""Đánh giá, xếp loại chất lượng viên chức (m55) — luồng qua API.

BẤT BIẾN
1. Bộ tiêu chí Mẫu 5.2 nạp sẵn: 3 nhóm 15/65/20, chọn đúng các mức như ảnh chụp hệ
   thống Trường thì tổng ban đầu = 74,9.
2. Viên chức chỉ sửa phần của mình trước khi nộp; không xem được phiếu người khác.
3. Hội đồng không chấm phiếu của chính mình; để trống cột Hội đồng = đồng ý tự chấm.
4. Viện đề xuất không cao hơn mức gợi ý theo điểm; không khoá kỳ khi vượt tỷ lệ.
"""
import io
import uuid

import pytest
from openpyxl import load_workbook

from app.tests.conftest import requires_db

_BASE = "/api/v1/staff-evaluations"
YEAR = 2030 + uuid.uuid4().int % 60  # tránh đụng kỳ của test khác (year UNIQUE)

SCREENSHOT = {
    "1.1": "4", "1.2": "4", "1.3": "5",
    "2.1": "10", "2.2": "13.5", "2.3": "8", "2.4": "3", "2.5": "2.5", "2.6": "4",
    "2.7": "2.5", "2.8": "2.5", "2.9": "3",
    "3.1": "1.5", "3.2": "4", "3.3": "0.5", "3.4": "1", "3.5": "1.2", "3.6": "0.8",
    "3.7": "1.7", "3.8": "0.6", "3.9": "0.8", "3.10": "0.8",
}


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    from app.core.redis_client import get_redis

    r = get_redis()
    for k in r.scan_iter("ratelimit:staff-eval-export:*"):
        r.delete(k)
    yield


def _template(client):
    tpl = next(t for t in client.get(f"{_BASE}/templates").json()["data"]
               if t["code"] == "NLU-5.2-KTV-NCV-KS")
    return client.get(f"{_BASE}/templates/{tpl['id']}").json()["data"]


def _choices(tree, picks):
    out = []
    for g in tree["groups"]:
        for c in g["criteria"]:
            lv = next(lv for lv in c["levels"] if float(lv["points"]) == float(picks[c["code"]]))
            out.append({"criterion_id": c["id"], "level_id": lv["id"]})
    return out


@requires_db
def test_template_seeded_matches_school_form(client, as_role):
    as_role("staff")
    tree = _template(client)
    assert [(g["code"], g["max_points"]) for g in tree["groups"]] == [
        ("1", "15.00"), ("2", "65.00"), ("3", "20.00")]
    assert sum(len(g["criteria"]) for g in tree["groups"]) == 22
    assert tree["bonus_max"] == "6.00"


@requires_db
def test_full_flow(client, db, as_role):
    member = as_role("staff")          # thành viên Hội đồng của kỳ
    as_role("office")
    tree = _template(client)
    res = client.post(f"{_BASE}/periods", json={
        "year": YEAR, "template_id": tree["id"], "council_user_ids": [str(member.id)],
    })
    assert res.status_code == 201, res.text
    pid = res.json()["data"]["id"]

    # ── Viên chức tự chấm đúng như ảnh ──
    staff = as_role("lab_manager")
    form = client.post(f"{_BASE}/periods/{pid}/my").json()["data"]
    fid = form["id"]
    assert client.post(f"{_BASE}/periods/{pid}/my").json()["data"]["id"] == fid
    res = client.put(f"{_BASE}/forms/{fid}/self", json={
        "items": _choices(tree, SCREENSHOT),
        "bonus": [{"description": "Bài báo tạp chí trong nước", "self_points": 2}],
        "staff_code": "001215", "self_class": "good",
        "nd90": {"political": "Lập trường tư tưởng vững vàng", "self_review": "Ưu: ..."},
    })
    assert res.status_code == 200, res.text
    d = res.json()["data"]
    assert (d["self"]["base"], d["self"]["final"]) == ("74.9", "76.9")
    assert [g["self_points"] for g in d["groups"]] == ["13.0", "49.0", "12.9"]
    assert d["suggested_class"] == "good"
    # vượt trần điểm cộng
    assert client.put(f"{_BASE}/forms/{fid}/self", json={
        "bonus": [{"description": "x", "self_points": 7}]}).status_code == 422
    assert client.post(f"{_BASE}/forms/{fid}/submit").json()["data"]["status"] == "submitted"
    assert client.put(f"{_BASE}/forms/{fid}/self", json={"self_class": "pass"}).status_code == 409

    # ── Người khác không xem được ──
    as_role("staff")
    assert client.get(f"{_BASE}/forms/{fid}").status_code == 403
    assert client.get(f"{_BASE}/periods/{pid}/overview").status_code == 403

    # ── Hội đồng chấm: đổi một tiêu chí, còn lại để trống = đồng ý ──
    from app.core.deps import get_current_user
    from app.main import app
    app.dependency_overrides[get_current_user] = lambda: member
    c22 = next(c for g in tree["groups"] for c in g["criteria"] if c["code"] == "2.2")
    lv12 = next(lv for lv in c22["levels"] if lv["points"] == "12.00")
    res = client.put(f"{_BASE}/forms/{fid}/council", json={
        "items": [{"criterion_id": c22["id"], "level_id": lv12["id"]}],
        "unit_class": "excellent",
    })
    assert res.status_code == 422  # cao hơn mức gợi ý theo điểm
    res = client.put(f"{_BASE}/forms/{fid}/council", json={
        "items": [{"criterion_id": c22["id"], "level_id": lv12["id"]}],
        "coefficient": 0.9,
    })
    assert res.status_code == 422  # hệ số khác 1 phải có lý do
    res = client.put(f"{_BASE}/forms/{fid}/council", json={
        "items": [{"criterion_id": c22["id"], "level_id": lv12["id"]}],
        "unit_class": "good", "council_comment": "Hoàn thành tốt",
    })
    assert res.status_code == 200, res.text
    d = res.json()["data"]
    assert (d["council"]["base"], d["council"]["final"]) == ("73.4", "75.4")
    assert d["self"]["final"] == "76.9"  # cột cá nhân giữ nguyên
    assert client.post(f"{_BASE}/forms/{fid}/review").json()["data"]["status"] == "reviewed"

    # ── Lãnh đạo chốt, tỷ lệ, khoá kỳ, xuất Excel ──
    as_role("leader")
    assert client.post(f"{_BASE}/forms/{fid}/finalize").json()["data"]["status"] == "finalized"
    ov = client.get(f"{_BASE}/periods/{pid}/overview").json()["data"]
    row = next(r for r in ov["rows"] if r["form_id"] == fid)
    assert (row["council_final"], row["unit_class"]) == ("75.4", "good")
    res = client.get(f"{_BASE}/periods/{pid}/export.xlsx")
    assert res.status_code == 200, res.text
    wb = load_workbook(io.BytesIO(res.content))
    names = [c.value for c in wb.worksheets[0]["B"]]
    assert staff.full_name in names or "Test lab_manager" in names
    assert "Chi tiết tiêu chí" in wb.sheetnames

    # Khoá kỳ: còn người chưa lập phiếu thì phải xác nhận rõ
    assert ov["counts"]["missing"] > 0  # DB test luôn có người dùng khác
    res = client.post(f"{_BASE}/periods/{pid}/lock")
    assert res.status_code == 422 and "chưa lập phiếu" in res.text
    res = client.post(f"{_BASE}/periods/{pid}/lock", json={"allow_missing": True})
    assert res.json()["data"]["status"] == "locked", res.text
    assert client.post(f"{_BASE}/forms/{fid}/unfinalize").status_code == 409  # khoá → chỉ xem
    assert client.post(f"{_BASE}/periods/{pid}/lock", json={"allow_missing": True}).status_code == 409
    assert client.post(f"{_BASE}/periods/{pid}/unlock").json()["data"]["status"] == "open"


@requires_db
def test_member_cannot_review_own_form(client, as_role):
    as_role("office")
    tree = _template(client)
    member = as_role("staff")
    as_role("office")
    pid = client.post(f"{_BASE}/periods", json={
        "year": YEAR + 1 if YEAR < 2089 else YEAR - 1, "template_id": tree["id"],
        "council_user_ids": [str(member.id)],
    }).json()["data"]["id"]
    from app.core.deps import get_current_user
    from app.main import app
    app.dependency_overrides[get_current_user] = lambda: member
    fid = client.post(f"{_BASE}/periods/{pid}/my").json()["data"]["id"]
    client.put(f"{_BASE}/forms/{fid}/self", json={
        "items": _choices(tree, SCREENSHOT), "self_class": "good"})
    client.post(f"{_BASE}/forms/{fid}/submit")
    assert client.put(f"{_BASE}/forms/{fid}/council", json={"council_comment": "x"}).status_code == 403
