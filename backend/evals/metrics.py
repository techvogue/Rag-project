import re
from typing import List, Set


def _normal(text: str) -> str:
    return " ".join(text.lower().split())


def contains(text: str, expected: str) -> bool:
    return _normal(expected) in _normal(text)


def hit_at_k(texts: List[str], expected: str) -> bool:
    return any(contains(t, expected) for t in texts)


def reciprocal_rank(texts: List[str], expected: str) -> float:
    for rank, text in enumerate(texts, 1):
        if contains(text, expected):
            return 1 / rank
    return 0.0


def cited_sources(answer: str) -> Set[int]:
    return {int(n) for n in re.findall(r"\[Source (\d+)\]", answer)}
