"""
SIRA Ranking Engine - Multi-factor paper relevance scoring
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Ranking Engine",
    description="Multi-factor paper relevance scoring service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "ranking"}

@app.get("/")
async def root():
    return {"message": "SIRA Ranking Engine", "version": "1.0.0"}