"""
PaperRanker: XGBoost learning-to-rank with heuristic fallback and A/B testing.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from services.feature_extractor import FeatureExtractor


class PaperRanker:
    """Ranks papers using XGBoost LambdaRank or a heuristic fallback.

    A/B testing:
        - Variant A (control): heuristic score = log(citation_count+1) * recency
        - Variant B (treatment): XGBoost model score
    """

    def __init__(
        self,
        model_path: str = "/tmp/ranking_model.json",
        ab_test_enabled: bool = True,
        ab_test_split: float = 0.5,
        recency_decay_days: float = 365.0,
        default_venue_prestige: float = 0.5,
    ) -> None:
        self.model_path = model_path
        self.ab_test_enabled = ab_test_enabled
        self.ab_test_split = ab_test_split
        self._model = None  # XGBoost Booster, loaded lazily
        self._feature_extractor = FeatureExtractor(
            recency_decay_days=recency_decay_days,
            default_venue_prestige=default_venue_prestige,
        )
        self._feedback: List[Dict[str, Any]] = []
        self._load_model()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def rank(
        self,
        papers: List[Dict[str, Any]],
        query_embedding: Optional[List[float]] = None,
        user_preferences: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
        seen_embeddings: Optional[List[List[float]]] = None,
    ) -> List[Dict[str, Any]]:
        """Return *papers* sorted by relevance score (descending).

        Each paper dict is augmented with a ``_score`` and ``_variant`` key.
        """
        if not papers:
            return []

        use_model = self._should_use_model(user_id)
        scored = []
        for paper in papers:
            paper_embedding = paper.get("embedding")
            sim = self._cosine_similarity(query_embedding, paper_embedding)
            features = self._feature_extractor.extract(
                paper,
                semantic_similarity=sim,
                seen_embeddings=seen_embeddings,
                paper_embedding=paper_embedding,
            )
            if use_model and self._model is not None:
                score = self._model_score(features)
                variant = "B"
            else:
                score = self._heuristic_score(features, paper, user_preferences)
                variant = "A"
            result = dict(paper)
            result["_score"] = float(score)
            result["_variant"] = variant
            scored.append(result)

        scored.sort(key=lambda p: p["_score"], reverse=True)
        return scored

    def collect_feedback(
        self, paper_id: str, user_id: str, score: float
    ) -> None:
        """Store user feedback for later retraining."""
        self._feedback.append(
            {
                "paper_id": paper_id,
                "user_id": user_id,
                "score": float(score),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def get_feedback(self) -> List[Dict[str, Any]]:
        return list(self._feedback)

    def retrain(self, feedback_data: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Train XGBoost LambdaRank on feedback data.

        feedback_data items must have keys: features (list[float]), relevance (float).
        Falls back to self._feedback if feedback_data is None.
        """
        try:
            import xgboost as xgb
        except ImportError:
            return {"status": "error", "message": "xgboost not installed"}

        data = feedback_data or self._feedback
        if not data:
            return {"status": "error", "message": "no feedback data"}

        # Expect items with 'features' and 'relevance' keys
        rows = [item for item in data if "features" in item and "relevance" in item]
        if not rows:
            return {"status": "error", "message": "feedback items missing features/relevance keys"}

        X = np.array([r["features"] for r in rows], dtype=np.float32)
        y = np.array([r["relevance"] for r in rows], dtype=np.float32)
        group = np.array([len(rows)], dtype=np.int32)

        dtrain = xgb.DMatrix(X, label=y)
        dtrain.set_group(group)

        params = {
            "objective": "rank:pairwise",
            "eval_metric": "ndcg",
            "eta": 0.1,
            "max_depth": 4,
            "n_estimators": 100,
        }
        self._model = xgb.train(params, dtrain, num_boost_round=100)
        self._save_model()
        return {"status": "ok", "n_samples": len(rows)}

    def get_model_info(self) -> Dict[str, Any]:
        return {
            "model_loaded": self._model is not None,
            "model_path": self.model_path,
            "ab_test_enabled": self.ab_test_enabled,
            "ab_test_split": self.ab_test_split,
            "feedback_count": len(self._feedback),
            "feature_names": FeatureExtractor.get_feature_names(),
        }

    def assign_variant(self, user_id: str) -> str:
        """Deterministically assign a user to variant A or B."""
        if not self.ab_test_enabled:
            return "A"
        digest = hashlib.md5(user_id.encode()).hexdigest()
        bucket = int(digest[:8], 16) / 0xFFFFFFFF
        return "B" if bucket < self.ab_test_split else "A"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _should_use_model(self, user_id: Optional[str]) -> bool:
        if self._model is None:
            return False
        if not self.ab_test_enabled:
            return True
        if user_id is None:
            return False
        return self.assign_variant(user_id) == "B"

    def _heuristic_score(
        self,
        features: np.ndarray,
        paper: Dict[str, Any],
        user_preferences: Optional[Dict[str, Any]],
    ) -> float:
        """Simple heuristic: weighted combination of features."""
        names = FeatureExtractor.get_feature_names()
        feat = dict(zip(names, features.tolist()))

        score = (
            0.25 * feat["citation_count"]
            + 0.20 * feat["recency_score"]
            + 0.25 * feat["semantic_similarity"]
            + 0.15 * feat["venue_prestige"]
            + 0.10 * feat["novelty_score"]
            + 0.05 * feat["citation_velocity"]
        )

        # Apply user preference boost
        if user_preferences:
            preferred_venues = user_preferences.get("preferred_venues", [])
            venue = (paper.get("venue") or paper.get("source") or "").lower()
            if any(v.lower() in venue for v in preferred_venues):
                score *= 1.2

            preferred_keywords = user_preferences.get("keywords", [])
            title = (paper.get("title") or "").lower()
            abstract = (paper.get("abstract") or "").lower()
            text = title + " " + abstract
            keyword_hits = sum(1 for kw in preferred_keywords if kw.lower() in text)
            score += 0.05 * keyword_hits

        return float(score)

    def _model_score(self, features: np.ndarray) -> float:
        try:
            import xgboost as xgb

            dm = xgb.DMatrix(features.reshape(1, -1))
            return float(self._model.predict(dm)[0])
        except Exception:
            return 0.0

    @staticmethod
    def _cosine_similarity(
        a: Optional[List[float]], b: Optional[List[float]]
    ) -> float:
        if not a or not b:
            return 0.0
        va = np.array(a, dtype=np.float32)
        vb = np.array(b, dtype=np.float32)
        na, nb = np.linalg.norm(va), np.linalg.norm(vb)
        if na == 0 or nb == 0:
            return 0.0
        return float(np.clip(np.dot(va, vb) / (na * nb), 0.0, 1.0))

    def _load_model(self) -> None:
        if not os.path.exists(self.model_path):
            return
        try:
            import xgboost as xgb

            self._model = xgb.Booster()
            self._model.load_model(self.model_path)
        except Exception:
            self._model = None

    def _save_model(self) -> None:
        if self._model is None:
            return
        try:
            self._model.save_model(self.model_path)
        except Exception:
            pass
