# SIRA Deployment

This directory contains deployment configurations for SIRA in various environments.

## Kubernetes Deployment

### Prerequisites

- Kubernetes cluster (1.25+)
- kubectl configured
- Helm 3.x
- Docker registry access

### Quick Deploy

1. Create namespace:
   ```bash
   kubectl apply -f kubernetes/namespace.yaml
   ```

2. Deploy with Helm:
   ```bash
   helm install sira helm/sira -n sira
   ```

### Configuration

Copy and modify the values file:
```bash
cp helm/sira/values.yaml helm/sira/values-production.yaml
# Edit values-production.yaml with your configuration
helm upgrade sira helm/sira -n sira -f helm/sira/values-production.yaml
```

## Docker Compose (Development)

For local development, use the docker-compose files in the root directory:

```bash
# Development
docker-compose up -d

# Testing
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

## Environment Variables

Key environment variables that need to be configured:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `OPENAI_API_KEY`: OpenAI API key for LLM features
- `JWT_SECRET_KEY`: Secret key for JWT tokens

See `.env.example` for a complete list.