# SIRA: Self-Initiated Research Agent

A production-grade AI research assistant that automatically discovers, analyzes, and synthesizes research papers from multiple academic sources.

## Architecture

SIRA follows a microservices architecture with the following services:

- **API Gateway**: FastAPI-based gateway with authentication and rate limiting
- **Scraper Service**: Multi-source academic paper discovery and ingestion
- **Parser Service**: PDF parsing and text extraction using GROBID
- **Embeddings Service**: Scientific text embedding generation with SciBERT
- **Ranking Engine**: Multi-factor paper relevance scoring and recommendations
- **Gap Analyzer**: Knowledge graph construction and research gap identification
- **Dialogue Agent**: LangGraph-based multi-agent conversation system
- **Report Generator**: Template-based report generation with multi-format export
- **User Profile Service**: User preferences and personalization

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.11+
- Node.js 18+ (for frontend)

### Development Setup

1. Clone the repository
2. Copy environment configuration:
   ```bash
   cp .env.example .env
   ```
3. Start all services:
   ```bash
   docker-compose up -d
   ```
4. Run database migrations:
   ```bash
   docker-compose exec api-gateway python -m alembic upgrade head
   ```

### API Documentation

Once running, access the API documentation at:
- API Gateway: http://localhost:8000/docs
- Individual service docs available at their respective ports

## Development

### Running Individual Services

Each service can be run independently for development:

```bash
# API Gateway
cd services/api-gateway
python -m uvicorn main:app --reload --port 8000

# Scraper Service
cd services/scraper
python -m uvicorn main:app --reload --port 8001
```

### Testing

Run the full test suite:
```bash
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

### Code Quality

Format code and run linting:
```bash
make format
make lint
make type-check
```

## Production Deployment

See [deployment/README.md](deployment/README.md) for Kubernetes deployment instructions.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## License

MIT License - see [LICENSE](LICENSE) for details.