"""두 쪽 보기 짝짓기 — 표지는 혼자, 가로로 넓은 쪽도 혼자, 나머지는 둘씩."""
from __future__ import annotations


def pair_pages(wide: list[bool], cover: bool = True) -> list[tuple[int, ...]]:
    """wide[i]는 i쪽이 가로로 넓은지. 읽는 순서대로 묶은 쪽 번호를 돌려준다."""
    out, i = [], 0
    while i < len(wide):
        alone = (i == 0 and cover) or wide[i] or i + 1 == len(wide) or wide[i + 1]
        out.append((i,) if alone else (i, i + 1))
        i += len(out[-1])
    return out


def screen_order(spread: tuple[int, ...], right_to_left: bool) -> tuple[int, ...]:
    """화면 왼쪽부터 놓을 순서."""
    return spread[::-1] if right_to_left else spread
