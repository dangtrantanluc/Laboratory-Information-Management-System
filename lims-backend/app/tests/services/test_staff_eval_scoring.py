"""Quy tắc tính điểm đánh giá viên chức (m55) — không cần DB.

Mốc đối chiếu: phiếu chụp từ hệ thống của Trường (Kỹ sư hạng III, năm 2026) — nhóm 1 =
13, nhóm 2 = 49, nhóm 3 = 12,9, tổng ban đầu 74,9, điểm cộng 2,0, hệ số 1.
"""
from decimal import Decimal

import pytest

from app.services import staff_eval_scoring as sc

GROUPS = {"1": Decimal("13"), "2": Decimal("49"), "3": Decimal("12.9")}


def test_screenshot_example():
    s = sc.side_score(GROUPS, bonus_raw=Decimal("2"), bonus_max=Decimal("6"),
                      coefficient=Decimal("1"), complete=True)
    assert s.base == Decimal("74.9")
    assert s.total == Decimal("76.9")
    # Làm tròn MỘT lần ở cuối: không có kiểu 76,9 ở cột này / 77,0 ở cột kia.
    assert s.final == Decimal("76.9")
    assert sc.class_by_score(s.final) == "good"


def test_bonus_capped_and_total_capped_at_100():
    s = sc.side_score({"1": Decimal("98")}, bonus_raw=Decimal("9"), bonus_max=Decimal("6"),
                      coefficient=Decimal("1"), complete=True)
    assert s.bonus == Decimal("6")
    assert s.total == Decimal("100")


def test_rounding_happens_once_half_up():
    s = sc.side_score({"1": Decimal("89.95")}, bonus_raw=Decimal("0"), bonus_max=Decimal("6"),
                      coefficient=Decimal("1"), complete=True)
    assert s.final == Decimal("90.0")
    s = sc.side_score({"1": Decimal("80")}, bonus_raw=Decimal("0"), bonus_max=Decimal("6"),
                      coefficient=Decimal("0.875"), complete=True)
    assert s.final == Decimal("70.0")


@pytest.mark.parametrize("score,cls", [
    ("100", "excellent"), ("90", "excellent"), ("89.9", "good"), ("70", "good"),
    ("69.9", "pass"), ("50", "pass"), ("49.9", "fail"), ("0", "fail"),
])
def test_thresholds_nd233(score, cls):
    assert sc.class_by_score(Decimal(score)) == cls


def test_blocking_cases():
    assert sc.suggest_class(Decimal("95"), discipline=True, months_worked=12,
                            part_year_excused=False)[0] == "fail"
    assert sc.suggest_class(Decimal("95"), discipline=False, months_worked=5,
                            part_year_excused=False)[0] is None
    # nghỉ thai sản / ốm: vẫn xếp loại theo thời gian thực tế
    assert sc.suggest_class(Decimal("95"), discipline=False, months_worked=5,
                            part_year_excused=True)[0] == "excellent"


def test_unit_class_cannot_exceed_suggestion():
    assert sc.unit_class_error("excellent", "good")
    assert sc.unit_class_error("good", "good") is None
    assert sc.unit_class_error("pass", "good") is None
    assert sc.unit_class_error("good", None)


def test_quota_20_percent_of_good():
    q = sc.quota(["good"] * 10 + ["excellent"] * 2, 20)
    assert (q.allowed, q.ok) == (2, True)
    q = sc.quota(["good"] * 9 + ["excellent"] * 2, 20)
    assert (q.allowed, q.ok) == (1, False)
    assert sc.quota(["good"] * 8 + ["excellent"] * 2, 25).ok
