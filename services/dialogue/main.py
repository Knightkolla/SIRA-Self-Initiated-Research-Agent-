"""
SIRA Dialogue Agent - LangGraph-based multi-agent conversation system
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA Dialogue Agent",
    description="LangGraph-based multi-agent conversation system",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "dialogue"}

@app.get("/")
async def root():
    return {"message": "SIRA Dialogue Agent", "version": "1.0.0"}