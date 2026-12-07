"""Reciprocal Rank Fusion for merging vector and keyword results (spec §8.3).

RRF score = sum over lists of 1 / (k + rank). k=60 is the value from the original
RRF paper (Cormack et al., 2009) and is a common default.
"""


def rrf(ranked_lists: list[list[str]], k: int = 60, limit: int | None = None) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for lst in ranked_lists:
        seen = set()
        for rank, item in enumerate(lst, start=1):
            if item in seen:
                continue
            seen.add(item)
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    ordered = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return ordered[:limit] if limit else ordered
