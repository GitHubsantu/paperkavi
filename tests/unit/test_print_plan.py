import pytest

from app.printing.plan import plan, select_pages
from app.services.shop import Problem


@pytest.mark.parametrize(
    ("pages", "copies", "nup", "edge", "printed", "sheets"),
    [
        (1, 1, 1, "single", 1, 1),
        (1, 3, 1, "long", 3, 3),
        (3, 2, 1, "short", 6, 4),
        (5, 3, 2, "long", 9, 6),
        (9, 2, 4, "single", 6, 6),
        (200, 100, 16, "long", 1300, 700),
    ],
)
def test_counts(pages: int, copies: int, nup: int, edge: str, printed: int, sheets: int) -> None:
    result = plan(pages, copies, "all", nup, edge)
    assert result.printed == printed
    assert result.sheets == sheets
    assert len(result.sequence) == sheets * (1 if edge == "single" else 2)


def test_boundaries() -> None:
    first = plan(6, 2, "4,1-2,5,6", 2, "long")
    assert first.groups == ((4, 1), (2, 5), (6,))
    assert first.sequence == (0, 1, 2, -1, 0, 1, 2, -1)
    second = plan(1, 1, "odd", 1, "short")
    assert first.sheets + second.sheets == 5
    assert select_pages(5, "even") == (2, 4)
    assert select_pages(5, "odd") == (1, 3, 5)


@pytest.mark.parametrize(
    "selection", ["-1", "0", "2-1", "3,3", "1-3,2", "1,,2", "4", "1-4", "1-", "x", "1.5"]
)
def test_invalid(selection: str) -> None:
    with pytest.raises(Problem):
        select_pages(3, selection)
