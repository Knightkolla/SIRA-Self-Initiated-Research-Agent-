"""
FastAPI routes for the Embeddings Service.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

logger = structlog.get_logger()
router = APIRouter()


# ------------------------------------------------------------------
# Request / Response schemas
# ------------------------------------------------------------------


class GenerateRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text to embed")
    model_name: str = Field("scibert", description="Model to use")


class GenerateResponse(BaseModel):
    embedding: List[float]
    model_name: str
    model_version: str
    dimensions: int


class BatchRequest(BaseModel):
    texts: List[str] = Field(..., min_items=1)
    model_name: str = "scibert"


class BatchResponse(BaseModel):
    embeddings: List[List[float]]
    model_name: str
    model_version: str
    count: int


class ModelInfo(BaseModel):
    name: str
    model_id: str
    version: str
    type: str
    loaded: bool


class SimilarityRequest(BaseModel):
    text_a: str
    text_b: str
    model_name: str = "scibert"


class SimilarityResponse(BaseModel):
    similarity: float
    model_name: str


class StoreRequest(BaseModel):
    paper_id: str
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    model_name: str = "scibert"


class StoreResponse(BaseModel):
    paper_id: str
    stored: bool
    model_version: str


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(10, ge=1, le=100)
    model_name: str = "scibert"
    score_threshold: float = 0.0


class SearchResult(BaseModel):
    id: str
    score: float
    metadata: Dict[str, Any]


class SearchResponse(BaseModel):
    results: List[SearchResult]
    query: str
    model_name: str


# ------------------------------------------------------------------
# Dependency injection helpers
# ------------------------------------------------------------------


def get_embedding_service():
    """Retrieve EmbeddingService from app state."""
    from fastapi import Request
    import inspect

    # We use a closure trick: the actual dependency is set in main.py
    # via app.dependency_overrides or app.state.
    # This placeholder is replaced at startup.
    raise NotImplementedError("EmbeddingService dependency not wired")


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------


@router.post("/generate", response_model=GenerateResponse)
async def generate_embedding(
    request: GenerateRequest,
    svc=Depends(get_embedding_service),
):
    """Generate an embedding for a single text."""
    try:
        embedding: np.ndarray = await svc.generate(
            request.text, model_name=request.model_name
        )
        version = svc._mm.get_model_version(request.model_name)
        return GenerateResponse(
            embedding=embedding.tolist(),
            model_name=request.model_name,
            model_version=version,
            dimensions=len(embedding),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/batch", response_model=BatchResponse)
async def batch_embeddings(
    request: BatchRequest,
    svc=Depends(get_embedding_service),
):
    """Generate embeddings for a batch of texts."""
    try:
        embeddings = await svc.generate_batch(
            request.texts, model_name=request.model_name
        )
        version = svc._mm.get_model_version(request.model_name)
        return BatchResponse(
            embeddings=[e.tolist() for e in embeddings],
            model_name=request.model_name,
            model_version=version,
            count=len(embeddings),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/models", response_model=List[ModelInfo])
async def list_models(svc=Depends(get_embedding_service)):
    """List all available embedding models with version info."""
    return svc._mm.list_models()


@router.post("/similarity", response_model=SimilarityResponse)
async def compute_similarity(
    request: SimilarityRequest,
    svc=Depends(get_embedding_service),
):
    """Compute cosine similarity between two texts."""
    try:
        score = svc._mm.similarity(
            request.text_a, request.text_b, model_name=request.model_name
        )
        return SimilarityResponse(similarity=score, model_name=request.model_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/store", response_model=StoreResponse)
async def store_embedding(
    request: StoreRequest,
    svc=Depends(get_embedding_service),
):
    """Store a paper embedding in Qdrant."""
    try:
        stored = await svc.store_embedding(
            paper_id=request.paper_id,
            text=request.text,
            metadata=request.metadata,
            model_name=request.model_name,
        )
        version = svc._mm.get_model_version(request.model_name)
        return StoreResponse(
            paper_id=request.paper_id, stored=stored, model_version=version
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/search", response_model=SearchResponse)
async def search_similar(
    request: SearchRequest,
    svc=Depends(get_embedding_service),
):
    """Search for similar papers in Qdrant."""
    try:
        results = await svc.search_similar(
            query_text=request.query,
            top_k=request.top_k,
            model_name=request.model_name,
            score_threshold=request.score_threshold,
        )
        return SearchResponse(
            results=[SearchResult(**r) for r in results],
            query=request.query,
            model_name=request.model_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
