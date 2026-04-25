"""
FastAPI routes for the Ranking Engine.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

logger = structlog.get_logger()
router = APIRouter()


# ------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------


class RankRequest(BaseModel):
    papers: List[Dict[str, Any]] = Field(..., min_items=1)
    query_embedding: Optional[List[float]] = None
    user_preferences: Optional[Dict[str, Any]] = None
    user_id: Optional[str] = None
    seen_embeddings: Optional[List[List[float]]] = None


class RankedPaper(BaseModel):
    paper: Dict[str, Any]
    score: float
    variant: str


class RankResponse(BaseModel):
    ranked_papers: List[RankedPaper]
    count: int


class FeedbackRequest(BaseModel):
    paper_id: str
    user_id: str
    score: float = Field(..., ge=0.0, le=5.0)


class FeedbackResponse(BaseModel):
    status: str
    paper_id: str


class FeaturesResponse(BaseModel):
    paper_id: str
    features: Dict[str, float]


class ModelInfoResponse(BaseModel):
    model_loaded: bool
    model_path: str
    ab_test_enabled: bool
    ab_test_split: float
    feedback_count: int
    feature_names: List[str]


# ------------------------------------------------------------------
# Dependency
# ------------------------------------------------------------------


def get_ranker():
    """Replaced at startup via app.dependency_overrides."""
    raise NotImplementedError("PaperRanker dependency not wired")


def get_feature_extractor():
    """Replaced at startup via app.dependency_overrides."""
    raise NotImplementedError("FeatureExtractor dependency not wired")


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------


@router.post("/papers", response_model=RankResponse)
async def rank_papers(
    request: RankRequest,
    ranker=Depends(get_ranker),
):
    """Rank a list of papers for a query."""
    try:
        ranked = ranker.rank(
            papers=request.papers,
            query_embedding=request.query_embedding,
            user_preferences=request.user_preferences,
            user_id=request.user_id,
            seen_embeddings=request.seen_embeddings,
        )
        result = [
            RankedPaper(
                paper={k: v for k, v in p.items() if not k.startswith("_")},
                score=p["_score"],
                variant=p["_variant"],
            )
            for p in ranked
        ]
        return RankResponse(ranked_papers=result, count=len(result))
    except Exception as exc:
        logger.error("rank_papers failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/feedback", response_model=FeedbackResponse)
async def collect_feedback(
    request: FeedbackRequest,
    ranker=Depends(get_ranker),
):
    """Collect user feedback for model improvement."""
    ranker.collect_feedback(
        paper_id=request.paper_id,
        user_id=request.user_id,
        score=request.score,
    )
    return FeedbackResponse(status="ok", paper_id=request.paper_id)


@router.get("/features/{paper_id}", response_model=FeaturesResponse)
async def get_features(
    paper_id: str,
    title: str = "",
    citation_count: int = 0,
    venue: str = "",
    published_date: Optional[str] = None,
    semantic_similarity: float = 0.0,
    extractor=Depends(get_feature_extractor),
):
    """Get ranking features for a paper (query-param based for simplicity)."""
    paper = {
        "id": paper_id,
        "title": title,
        "citation_count": citation_count,
        "venue": venue,
        "published_date": published_date,
    }
    features = extractor.extract_dict(paper, semantic_similarity=semantic_similarity)
    return FeaturesResponse(paper_id=paper_id, features=features)


@router.get("/model/info", response_model=ModelInfoResponse)
async def model_info(ranker=Depends(get_ranker)):
    """Get current model info and A/B test configuration."""
    info = ranker.get_model_info()
    return ModelInfoResponse(**info)
