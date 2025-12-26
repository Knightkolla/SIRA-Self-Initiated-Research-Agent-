"""
SIRA Parser Service - PDF parsing and text extraction
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Parser Service",
    description="PDF parsing and text extraction service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "parser"}

@app.get("/")
async def root():
    return {"message": "SIRA Parser Service", "version": "1.0.0"}