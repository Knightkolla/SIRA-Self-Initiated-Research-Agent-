"""
Unit tests for FeatureExtractor.
"""
import math
import sys
import os
from datetime import datetime, timezone, timedelta

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.feature_extractor import FeatureExtractor


@pytest.fixture
def extractor():
    return FeatureExtractor(recency_decay_days=365.0, default_venue_prestige=0.5)


# ------------------------------------------------------------------
# Citation count
# ------------------------------------------------------------------

def test_citation_count_log_scaled(extractor):
    paper = {"citation_count": 100}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("citation_count")
    assert abs(features[idx] - math.log1p(100)) < 1e-5


def test_citation_count_zero(extractor):
    paper = {"citation_count": 0}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("citation_count")
    assert features[idx] == 0.0


# ------------------------------------------------------------------
# Recency score
# ------------------------------------------------------------------

def test_recency_score_recent_paper(extractor):
    today = datetime.now(timezone.utc).isoformat()
    paper = {"published_date": today}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("recency_score")
    assert features[idx] > 0.99


def test_recency_score_old_paper(extractor):
    old_date = (datetime.now(timezone.utc) - timedelta(days=3650)).isoformat()
    paper = {"published_date": old_date}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("recency_score")
    assert features[idx] < 0.01


def test_recency_score_decreases_with_age(extractor):
    newer_date = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    older_date = (datetime.now(timezone.utc) - timedelta(days=365)).isoformat()
    newer_paper = {"published_date": newer_date}
    older_paper = {"published_date": older_date}
    names = FeatureExtractor.get_feature_names()
    idx = names.index("recency_score")
    newer_score = extractor.extract(newer_paper)[idx]
    older_score = extractor.extract(older_paper)[idx]
    assert newer_score > older_score


# ------------------------------------------------------------------
# Venue prestige
# ------------------------------------------------------------------

def test_venue_prestige_known_venue(extractor):
    paper = {"venue": "neurips"}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("venue_prestige")
    assert abs(features[idx] - 0.92) < 1e-5


def test_venue_prestige_unknown_venue(extractor):
    paper = {"venue": "some_random_workshop_2099"}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("venue_prestige")
    assert abs(features[idx] - 0.5) < 1e-5


def test_venue_prestige_substring_match(extractor):
    paper = {"venue": "neurips 2023"}
    features = extractor.extract(paper)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("venue_prestige")
    assert abs(features[idx] - 0.92) < 1e-5


# ------------------------------------------------------------------
# Feature array shape / names
# ------------------------------------------------------------------

def test_feature_array_length(extractor):
    paper = {"citation_count": 10, "venue": "arxiv"}
    features = extractor.extract(paper)
    assert len(features) == 6


def test_get_feature_names_returns_list(extractor):
    names = FeatureExtractor.get_feature_names()
    assert isinstance(names, list)
    assert len(names) == 6
    assert all(isinstance(n, str) for n in names)


# ------------------------------------------------------------------
# Novelty score
# ------------------------------------------------------------------

def test_novelty_score_no_seen(extractor):
    paper = {"citation_count": 5}
    embedding = [0.1, 0.2, 0.3]
    features = extractor.extract(paper, seen_embeddings=None, paper_embedding=embedding)
    names = FeatureExtractor.get_feature_names()
    idx = names.index("novelty_score")
    assert features[idx] == 1.0


def test_novelty_score_identical_embedding(extractor):
    paper = {"citation_count": 5}
    embedding = [1.0, 0.0, 0.0]
    features = extractor.extract(
        paper,
        seen_embeddings=[embedding],
        paper_embedding=embedding,
    )
    names = FeatureExtractor.get_feature_names()
    idx = names.index("novelty_score")
    assert abs(features[idx] - 0.0) < 1e-5
