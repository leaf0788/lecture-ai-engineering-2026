import pytest

from app.gate import CHECK_NAMES, check_answer


@pytest.mark.parametrize(
    ("answer", "retrieved", "expected"),
    [
        ("固定します（第2回・PDF p.52）", {(2, 52)}, True),
        ("固定します（第2回・PDF p.99）", {(2, 52)}, False),
        ("第2回・PDF p.51, p.52", {(2, 51), (2, 52)}, True),
        ("第2回・PDF p.51, p.52", {(2, 51)}, False),
        ("第2回・PDF p.51、52／第3回・PDF p.9", {(2, 51), (2, 52), (3, 9)}, True),
        ("第2回・PDF p.52／第3回・PDF p.52", {(2, 52)}, False),
        ("固定します。", {(2, 52)}, False),
        ("第2回・PDF p.52", set(), False),
    ],
)
def test_cited_pages(answer, retrieved, expected):
    checks = check_answer(answer, ["search_materials"], [], 2, retrieved)
    assert checks["cited_pages_retrieved"] is expected


def test_unknown_citation_is_the_only_failing_check():
    checks = check_answer("第2回・PDF p.99", ["search_materials"], [], 2, {(2, 52)})
    assert {name for name, ok in checks.items() if not ok} == {"cited_pages_retrieved"}
    assert set(checks) <= set(CHECK_NAMES)
