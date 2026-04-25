"""
Feature extraction for paper ranking signals.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np


# Known venue prestige scores (0-1 scale)
VENUE_PRESTIGE: Dict[str, float] = {
    "nature": 1.0,
    "science": 1.0,
    "cell": 0.95,
    "nejm": 0.95,
    "lancet": 0.93,
    "neurips": 0.92,
    "icml": 0.90,
    "iclr": 0.90,
    "acl": 0.88,
    "emnlp": 0.85,
    "cvpr": 0.88,
    "iccv": 0.87,
    "sigir": 0.85,
    "www": 0.83,
    "aaai": 0.82,
    "ijcai": 0.80,
    "arxiv": 0.50,
    "biorxiv": 0.45,
    "openreview": 0.50,
}

FEATURE_NAMES = [
    "citation_count",
    "citation_velocity",
    "venue_prestige",
    "recency_score",
    "semantic_similarity",
    "novelty_score",
]


class FeatureExtractor:
    """Extracts numerical ranking features from a paper dict."""

    def __init__(
        self,
        recency_decay_days: float = 365.0,
        default_venue_prestige: float = 0.5,
    ) -> None:
        self.recency_decay_days = recency_decay_days
        self.default_venue_prestige = default_venue_prestige

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        paper: Dict[str, Any],
        semantic_similarity: float = 0.0,
        seen_embeddings: Optional[List[List[float]]] = None,
        paper_embedding: Optional[List[float]] = None,
    ) -> np.ndarray:
        """Return a 1-D numpy array of features for *paper*.

        Args:
            paper: Paper dict with keys like citation_count, published_date, venue, etc.
            semantic_similarity: Pre-computed cosine similarity to the query (0-1).
            seen_embeddings: List of embeddings for papers already seen by the user.
            paper_embedding: Embedding of this paper (used for novelty computation).
        """
        features = {
            "citation_count": self._citation_count(paper),
            "citation_velocity": self._citation_velocity(paper),
            "venue_prestige": self._venue_prestige(paper),
            "recency_score": self._recency_score(paper),
            "semantic_similarity": float(np.clip(semantic_similarity, 0.0, 1.0)),
            "novelty_score": self._novelty_score(paper_embedding, seen_embeddings),
        }
        return np.array([features[name] for name in FEATURE_NAMES], dtype=np.float32)

    def extract_dict(
        self,
        paper: Dict[str, Any],
        semantic_similarity: float = 0.0,
        seen_embeddings: Optional[List[List[float]]] = None,
        paper_embedding: Optional[List[float]] = None,
    ) -> Dict[str, float]:
        """Same as extract() but returns a dict keyed by feature name."""
        arr = self.extract(paper, semantic_similarity, seen_embeddings, paper_embedding)
        return dict(zip(FEATURE_NAMES, arr.tolist()))

    @staticmethod
    def get_feature_names() -> List[str]:
        """Return ordered list of feature names."""
        return list(FEATURE_NAMES)

    # ------------------------------------------------------------------
    # Individual feature computations
    # ------------------------------------------------------------------

    def _citation_count(self, paper: Dict[str, Any]) -> float:
        raw = paper.get("citation_count", 0) or 0
        # Log-scale to reduce outlier influence
        return float(math.log1p(max(0, int(raw))))

    def _citation_velocity(self, paper: Dict[str, Any]) -> float:
        """Citations per day since publication (log-scaled)."""
        citations = max(0, int(paper.get("citation_count", 0) or 0))
        age_days = self._age_days(paper)
        if age_days <= 0:
            return 0.0
        velocity = citations / age_days
        return float(math.log1p(velocity))

    def _venue_prestige(self, paper: Dict[str, Any]) -> float:
        venue = (paper.get("venue") or paper.get("source") or "").lower().strip()
        # Try exact match first, then substring match
        if venue in VENUE_PRESTIGE:
            return VENUE_PRESTIGE[venue]
        for key, score in VENUE_PRESTIGE.items():
            if key in venue:
                return score
        return self.default_venue_prestige

    def _recency_score(self, paper: Dict[str, Any]) -> float:
        """Exponential decay: score = exp(-age_days / decay_days)."""
        age_days = self._age_days(paper)
        if age_days < 0:
            return 1.0
        return float(math.exp(-age_days / self.recency_decay_days))

    def _novelty_score(
        self,
        paper_embedding: Optional[List[float]],
        seen_embeddings: Optional[List[List[float]]],
    ) -> float:
        """1 - max_cosine_similarity_to_seen_papers."""
        if not paper_embedding or not seen_embeddings:
            return 1.0
        p = np.array(paper_embedding, dtype=np.float32)
        p_norm = np.linalg.norm(p)
        if p_norm == 0:
            return 1.0
        max_sim = 0.0
        for seen in seen_embeddings:
            s = np.array(seen, dtype=np.float32)
            s_norm = np.linalg.norm(s)
            if s_norm == 0:
                continue
            sim = float(np.dot(p, s) / (p_norm * s_norm))
            max_sim = max(max_sim, sim)
        return float(np.clip(1.0 - max_sim, 0.0, 1.0))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _age_days(self, paper: Dict[str, Any]) -> float:
        """Days since publication. Returns 0 if date is missing/unparseable."""
        pub_date = paper.get("published_date") or paper.get("publication_date")
        if pub_date is None:
            return 0.0
        if isinstance(pub_date, datetime):
            dt = pub_date
        else:
            try:
                dt = datetime.fromisoformat(str(pub_date))
            except (ValueError, TypeError):
                return 0.0
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = now - dt
        return max(0.0, delta.total_seconds() / 86400.0)
