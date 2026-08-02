from lumina.search import cosine_similarity, hybrid_score, rank_assets


def test_cosine_similarity_handles_identical_vectors():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0


def test_hybrid_search_uses_semantic_ranking():
    assets = [
        {
            "id": "beach",
            "title": "Quiet Coast",
            "caption": "A calm shoreline at sunset.",
            "tags": ["ocean"],
            "dominant_colors": ["orange"],
            "embedding": [1.0, 0.0],
        },
        {
            "id": "city",
            "title": "City Lines",
            "caption": "A concrete office tower.",
            "tags": ["architecture"],
            "dominant_colors": ["gray"],
            "embedding": [0.0, 1.0],
        },
    ]
    results = rank_assets(assets, "vacation by the sea", [1.0, 0.0])
    assert results[0]["id"] == "beach"
    assert results[0]["semantic_score"] == 1.0


def test_keyword_search_remains_available_without_embeddings():
    score = hybrid_score("red mountain", "A red mountain at dawn", None, None)
    assert score.combined == 1.0
