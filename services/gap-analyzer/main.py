"""
SIRA Gap Analyzer - Knowledge graph construction and research gap identification
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Gap Analyzer",
    description="Knowledge graph construction and research gap identification service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "gap-analyzer"}

@app.get("/")
async def root():
    return {"message": "SIRA Gap Analyzer", "version": "1.0.0"}