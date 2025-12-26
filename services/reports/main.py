"""
SIRA Report Generator - Template-based report generation
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Report Generator",
    description="Template-based report generation service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "reports"}

@app.get("/")
async def root():
    return {"message": "SIRA Report Generator", "version": "1.0.0"}