"""
SIRA Scraper Service - Academic paper discovery and ingestion
"""
from fastapi import FastAPI
import structlog

logger = structlog.get_logger()

app = FastAPI(
    title="SIRA Scraper Service",
    description="Academic paper discovery and ingestion service",
    version="1.0.0",
)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "scraper"}


@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "SIRA Scraper Service", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)