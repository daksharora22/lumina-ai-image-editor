from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class SearchScore:
    semantic: float
    lexical: float
    combined: float


def cosine_similarity(left: list[float] | None, right: list[float] | None) -> float:
    """Return cosine similarity, or zero when vectors are missing or incompatible."""
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0


def lexical_similarity(query: str, document: str) -> float:
    """Return the fraction of meaningful query terms found in the document."""
    terms = {term.lower() for term in query.split() if len(term) > 1}
    if not terms:
        return 0.0
    haystack = document.lower()
    return sum(term in haystack for term in terms) / len(terms)


def hybrid_score(
    query: str,
    document: str,
    query_embedding: list[float] | None,
    document_embedding: list[float] | None,
) -> SearchScore:
    """Blend semantic retrieval with exact lexical evidence."""
    semantic = cosine_similarity(query_embedding, document_embedding)
    lexical = lexical_similarity(query, document)
    semantic_weight = 0.82 if query_embedding and document_embedding else 0.0
    lexical_weight = 1.0 - semantic_weight
    combined = semantic * semantic_weight + lexical * lexical_weight
    return SearchScore(semantic=semantic, lexical=lexical, combined=combined)


def rank_assets(
    assets: list[dict],
    query: str,
    query_embedding: list[float] | None,
) -> list[dict]:
    """Rank asset dictionaries while retaining explainable component scores."""
    ranked: list[dict] = []
    for original in assets:
        asset = dict(original)
        document = " ".join(
            [
                asset.get("title", ""),
                asset.get("caption", ""),
                " ".join(asset.get("tags", [])),
                " ".join(asset.get("dominant_colors", [])),
            ]
        )
        score = hybrid_score(query, document, query_embedding, asset.get("embedding"))
        asset["search_score"] = score.combined
        asset["semantic_score"] = score.semantic
        asset["lexical_score"] = score.lexical
        if score.combined >= (0.12 if query_embedding and asset.get("embedding") else 0.01):
            ranked.append(asset)
    return sorted(ranked, key=lambda asset: asset["search_score"], reverse=True)
