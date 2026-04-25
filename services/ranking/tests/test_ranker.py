"""
Unit tests for PaperRanker.
"""
import sys
import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.ranker import PaperRanker


def make_ranker(**kwargs) -> PaperRanker:
    """Create a PaperRanker with no model file (heuristic-only by default)."""
    defaults = dict(
        model_path="/tmp/nonexistent_model_test.json",
        ab_test_enabled=True,
        ab_test_split=0.5,
        recency_decay_days=365.0,
        default_venue_prestige=0.5,
    )
    defaults.update(kwargs)
    return PaperRanker(**defaults)


SAMPLE_PAPERS = [
    {"id": "p1", "title": "Paper A", "citation_count": 10, "venue": "arxiv"},
    {"id": "p2", "title": "Paper B", "citation_count": 500, "venue": "neurips"},
    {"id": "p3", "title": "Paper C", "citation_count": 1, "venue": "biorxiv"},
]


# ------------------------------------------------------------------
# rank() basics
# ------------------------------------------------------------------

def test_rank_returns_sorted_descending():
    ranker = make_ranker()
    results = ranker.rank(SAMPLE_PAPERS)
    scores = [p["_score"] for p in results]
    assert scores == sorted(scores, reverse=True)


def test_rank_augments_with_score_and_variant():
    ranker = make_ranker()
    results = ranker.rank(SAMPLE_PAPERS)
    for paper in results:
        assert "_score" in paper
        assert "_variant" in paper


def test_rank_empty_papers():
    ranker = make_ranker()
    assert ranker.rank([]) == []


def test_heuristic_fallback_when_no_model():
    ranker = make_ranker()
    assert ranker._model is None
    results = ranker.rank(SAMPLE_PAPERS, user_id="user-123")
    for paper in results:
        assert paper["_variant"] == "A"


# ------------------------------------------------------------------
# Feedback
# ------------------------------------------------------------------

def test_collect_feedback_stores_data():
    ranker = make_ranker()
    ranker.collect_feedback(paper_id="p1", user_id="u1", score=4.5)
    fb = ranker.get_feedback()
    assert len(fb) == 1
    assert fb[0]["paper_id"] == "p1"
    assert fb[0]["user_id"] == "u1"
    assert fb[0]["score"] == 4.5


def test_get_feedback_returns_list():
    ranker = make_ranker()
    result = ranker.get_feedback()
    assert isinstance(result, list)


# ------------------------------------------------------------------
# A/B variant assignment
# ------------------------------------------------------------------

def test_ab_variant_deterministic():
    ranker = make_ranker(ab_test_enabled=True)
    v1 = ranker.assign_variant("user-abc")
    v2 = ranker.assign_variant("user-abc")
    assert v1 == v2


def test_ab_variant_disabled():
    ranker = make_ranker(ab_test_enabled=False)
    assert ranker.assign_variant("any-user") == "A"


# ------------------------------------------------------------------
# User preference boost
# ------------------------------------------------------------------

def test_user_preference_boost():
    ranker = make_ranker()
    papers = [
        {"id": "p1", "title": "Deep learning", "citation_count": 50, "venue": "neurips"},
        {"id": "p2", "title": "Deep learning", "citation_count": 50, "venue": "arxiv"},
    ]
    user_prefs = {"preferred_venues": ["neurips"]}
    results = ranker.rank(papers, user_preferences=user_prefs)
    # neurips paper should score higher due to preference boost
    neurips_score = next(p["_score"] for p in results if p["id"] == "p1")
    arxiv_score = next(p["_score"] for p in results if p["id"] == "p2")
    assert neurips_score > arxiv_score


# ------------------------------------------------------------------
# Query embedding influence
# ------------------------------------------------------------------

def test_rank_with_query_embedding():
    ranker = make_ranker()
    query_emb = [1.0, 0.0, 0.0]
    papers = [
        {"id": "p1", "title": "Relevant", "citation_count": 5,
         "embedding": [1.0, 0.0, 0.0]},   # identical to query
        {"id": "p2", "title": "Unrelated", "citation_count": 5,
         "embedding": [0.0, 1.0, 0.0]},   # orthogonal to query
    ]
    results = ranker.rank(papers, query_embedding=query_emb)
    p1_score = next(p["_score"] for p in results if p["id"] == "p1")
    p2_score = next(p["_score"] for p in results if p["id"] == "p2")
    assert p1_score > p2_score
