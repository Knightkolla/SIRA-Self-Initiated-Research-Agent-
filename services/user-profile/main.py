"""
SIRA User Profile Service - User preferences and personalization
"""
from fastapi import FastAPI

app = FastAPI(
    title="SIRA User Profile Service",
    description="User preferences and personalization service",
    version="1.0.0",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "user-profile"}

@app.get("/")
async def root():
    return {"message": "SIRA User Profile Service", "version": "1.0.0"}