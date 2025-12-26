"""
SIRA Embeddings Service - Scientific text embedding generation
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Embeddings Service",
    description="Scientific text embedding generation service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "embeddings"}

@app.get("/")
async def root():
    return {"message": "SIRA Embeddings Service", "version": "1.0.0"}