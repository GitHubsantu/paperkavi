import re
from dataclasses import dataclass
from itertools import batched

from app.services.shop import Problem

GRIDS = {1: (1, 1), 2: (1, 2), 4: (2, 2), 6: (2, 3), 9: (3, 3), 16: (4, 4)}
SIDES = {"single": "Single-sided", "long": "Duplex · long edge", "short": "Duplex · short edge"}


def select_pages(pages: int, selection: str) -> tuple[int, ...]:
    if not 1 <= pages <= 200:
        raise Problem("Page count outside supported limits.", 422)
    text = selection.strip().lower()
    if text in ("", "all", "odd", "even"):
        result = list(range(1, pages + 1))
        if text == "odd":
            result = result[::2]
        if text == "even":
            result = result[1::2]
    else:
        result = []
        if len(text) > 800:
            raise Problem("Page range is too long.", 422)
        for part in text.split(","):
            match = re.fullmatch(r"([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?", part.strip())
            if not match:
                raise Problem("Use all, odd, even or a page range such as 1-3,5.", 422)
            start = int(match[1])
            end = int(match[2] or start)
            if not start <= end <= pages or len(result) + end - start + 1 > pages:
                raise Problem("Check the range against the number of pages.", 422)
            result.extend(range(start, end + 1))
    if not result or len(result) != len(set(result)):
        raise Problem("Choose at least one page and avoid repeated pages.", 422)
    return tuple(result)


@dataclass(frozen=True)
class Plan:
    groups: tuple[tuple[int, ...], ...]
    copies: int
    duplex: str
    nup: int

    @property
    def printed(self) -> int:
        return len(self.groups) * self.copies

    @property
    def sheets(self) -> int:
        return (
            self.printed if self.duplex == "single" else ((len(self.groups) + 1) // 2) * self.copies
        )

    @property
    def sequence(self) -> tuple[int, ...]:
        sequence = tuple(range(len(self.groups)))
        if self.duplex != "single" and len(sequence) % 2:
            sequence += (-1,)
        return sequence * self.copies


def plan(
    pages: int, copies: int, selection: str = "all", nup: int = 1, duplex: str = "single"
) -> Plan:
    if nup not in GRIDS or duplex not in SIDES or not 1 <= copies <= 100:
        raise Problem("Unsupported layout, copies or duplex option.", 422)
    selected = select_pages(pages, selection)
    return Plan(tuple(batched(selected, nup)), copies, duplex, nup)
