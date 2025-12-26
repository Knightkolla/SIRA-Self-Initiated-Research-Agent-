"""
Integration tests for service health checks
"""
import pytest
import httpx
import asyncio


class TestHealthChecks:
    """Test health check endpoints for all services"""
    
    services = [
        ("api-gateway", "http://api-gateway:8000"),
        ("scraper", "http://scraper-service:8001"),
        ("parser", "http://parser-service:8002"),
        ("embeddings", "http://embeddings-service:8003"),
        ("ranking", "http://ranking-engine:8004"),
        ("gap-analyzer", "http://gap-analyzer:8005"),
        ("dialogue", "http://dialogue-agent:8006"),
        ("reports", "http://report-generator:8007"),
        ("user-profile", "http://user-profile:8008"),
    ]
    
    @pytest.mark.asyncio
    async def test_all_services_healthy(self):
        """Test that all services respond to health checks"""
        async with httpx.AsyncClient() as client:
            tasks = []
            for service_name, base_url in self.services:
                task = self._check_service_health(client, service_name, base_url)
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Check that all services are healthy
            for i, result in enumerate(results):
                service_name = self.services[i][0]
                if isinstance(result, Exception):
                    pytest.fail(f"Service {service_name} health check failed: {result}")
                assert result is True, f"Service {service_name} is not healthy"
    
    async def _check_service_health(self, client: httpx.AsyncClient, service_name: str, base_url: str) -> bool:
        """Check health of a single service"""
        try:
            response = await client.get(f"{base_url}/health", timeout=10.0)
            if response.status_code == 200:
                data = response.json()
                return data.get("status") == "healthy"
            return False
        except Exception as e:
            print(f"Health check failed for {service_name}: {e}")
            return False