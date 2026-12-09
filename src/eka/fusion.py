"""Reciprocal Rank Fusion (Cormack et al., 2009)."""
from __future__ import annotations
from typing import Hashable, Sequence


def reciprocal_rank_fusion(rankings: Sequence[Sequence[Hashable]], k: int = 60,
                           weights: Sequence[float] | None = None) -> list[tuple[Hashable, float]]:
    """Fuse several ranked lists of ids.

    score(d) = sum_i  w_i / (k + rank_i(d))      with rank starting at 1.
    A list that does not contain d contributes nothing. Ties are broken by the order in which an id
    first appears (list order, then position) so results are deterministic.
    """
    if k < 1:
        raise ValueError("k must be >= 1")
    if weights is None:
        weights = [1.0] * len(rankings)
    if len(weights) != len(rankings):
        raise ValueError("weights and rankings must have the same length")
    scores: dict[Hashable, float] = {}
    first_seen: dict[Hashable, int] = {}
    for w, ranking in zip(weights, rankings):
        seen_in_list = set()
        for pos, doc in enumerate(ranking, start=1):
            if doc in seen_in_list:           # duplicates inside one list count once (best rank)
                continue
            seen_in_list.add(doc)
            scores[doc] = scores.get(doc, 0.0) + w / (k + pos)
            first_seen.setdefault(doc, len(first_seen))
    return sorted(scores.items(), key=lambda kv: (-kv[1], first_seen[kv[0]]))
