# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AmplyAI is an autonomous marketing agent platform for SMBs that uses multi-agent orchestration to automate paid and organic marketing efforts. The system features a Next.js frontend, FastAPI backend, and LangGraph-based agent orchestration deployed on GCP.

## Architecture

The codebase is organized into three main services:

### Frontend (`frontend/`)
- **Framework**: Next.js 14 with React, TypeScript, and Tailwind CSS
- **Port**: 3000
- **Key directories**:
  - `src/app/`: Next.js App Router pages
  - `src/components/`: Reusable React components
  - `src/contexts/`: React contexts (AuthContext, etc.)
  - `src/lib/api/`: API client and service functions
  - `src/types/`: TypeScript type definitions

### Backend (`backend/`)
- **Framework**: FastAPI with Python 3.11+
- **Port**: 8000
- **Key directories**:
  - `main.py`: FastAPI application entry point
  - `app/models/`: SQLAlchemy models (user, business, campaigns, agents)
  - `app/api/routes/`: API route handlers (auth, business, campaigns, analytics, agents)
  - `app/services/`: Business logic services including RAG ingestion and vector store
  - `app/core/`: Configuration, database, and logging setup

### Agents (`agents/`)
- **Framework**: LangGraph with Vertex AI
- **Port**: 8001
- **Key files**:
  - `main.py`: Agent service entry point
  - `services/orchestrator.py`: LangGraph-based multi-agent workflow coordinator
  - `agents/`: Individual agent implementations (content generation, compliance audit, etc.)

## Common Development Commands

### Local Development (Docker Compose)

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

### Frontend Development

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev

# Run type checking
npm run type-check

# Run linting
npm run lint

# Run tests
npm test

# Run tests in watch mode
npm test:watch

# Run tests with coverage
npm test:coverage

# Build for production
npm run build

# Start production server
npm start
```

### Backend Development

```bash
cd backend

# Install dependencies
pip install -r requirements.txt

# Run development server (with hot reload)
python main.py

# Run production server
uvicorn main:app --host 0.0.0.0 --port 8000

# Run tests
pytest

# Run tests with async support
pytest-asyncio

# Format code
black .

# Sort imports
isort .

# Type checking
mypy .
```

### Database Management

```bash
# Run migrations (when implemented with Alembic)
cd backend
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"

# Rollback migration
alembic downgrade -1
```

### Agent Service

```bash
cd agents

# Install dependencies
pip install -r requirements.txt

# Run agent service
python main.py
```

## Key Architectural Patterns

### Multi-Agent Orchestration with LangGraph

The agent orchestration system uses LangGraph to coordinate multiple specialized agents. Key workflows:

1. **Campaign Launch Workflow**: Content Generation → Compliance Audit → Audience Targeting → Publishing → Analytics
   - Includes compliance audit loop: content is regenerated if compliance score < 0.9
   - Manual review required for scores between 0.7-0.9

2. **Content Audit Workflow**: Generate Content → Audit → Optimize (if needed, loop back to audit)

3. **AI Assistant Workflow**: Understand Query → Gather Context → Generate Response → Execute Action (if needed)

The orchestrator in `agents/services/orchestrator.py` manages:
- State management across workflow nodes
- Conditional edge routing based on compliance scores
- Error handling and recovery
- Workflow execution tracking

### RAG System Architecture

The RAG ingestion system (`backend/app/services/rag_ingestion.py`) handles vectorization of business profiles:

1. **Document Preparation**: Extracts content from business profiles, brand guidelines, and product catalogs
2. **Chunking**: Uses RecursiveCharacterTextSplitter (1000 char chunks, 100 overlap)
3. **Embedding**: Vertex AI textembedding-gecko@003 model
4. **Storage**: Vector store service with per-business collections (format: `business_{business_id}`)
5. **Search**: Similarity search with metadata filtering

Key methods:
- `ingest_business_profile()`: Main ingestion entry point
- `search_business_context()`: Query business knowledge base
- `delete_business_data()`: Cleanup vectorized data

### Authentication & Security

- **RBAC**: User model includes role-based access control with `is_active`, `is_verified`, `is_superuser` flags
- **Password Hashing**: Uses Passlib with bcrypt
- **Token Management**: JWT-based authentication with configurable expiry
- **OAuth**: 3-legged OAuth 2.0 for Meta, TikTok, and LinkedIn integrations
- **Encryption**: OAuth tokens and sensitive data encrypted using app-level encryption before database storage

### Database Models

Key SQLAlchemy models in `backend/app/models/`:
- **User**: Authentication, RBAC, relationships to profiles and business profiles
- **BusinessProfile**: Business identity, target audience, brand voice, competitive landscape
- **BrandGuidelines**: Color palettes, typography, logo rules, compliance requirements
- **ProductCatalog**: Products with pricing, benefits, keywords, and marketing data
- **PlatformConnection**: OAuth connections to social platforms
- **Campaign**: Marketing campaign metadata and status
- **WorkflowRun**: Agent workflow execution tracking

All models use UUID primary keys and include created_at/updated_at timestamps.

## Environment Configuration

The application uses Pydantic Settings for configuration management (`backend/app/core/config.py`):

- **Environment Detection**: `is_production` and `is_development` properties
- **Database**: PostgreSQL with separate test database URL
- **Redis**: Session and cache management
- **GCP**: Project ID, region, Vertex AI location
- **Social Media APIs**: Meta, TikTok, LinkedIn OAuth credentials
- **Security**: Secret keys, JWT configuration, encryption keys
- **Monitoring**: LangSmith API integration for agent tracing

Environment variables are loaded from `.env` files (not committed to repo).

## GCP Deployment

The application is designed for GCP deployment:

- **Cloud Run**: Frontend and backend (stateless services)
- **GKE**: Agent orchestration (stateful, requires persistent connections)
- **Cloud SQL**: PostgreSQL database
- **Vertex AI Matching Engine**: Vector search for RAG
- **Vertex AI**: LLM models (Gemini 1.5 Pro for orchestration, text-embedding-gecko@003 for embeddings)
- **Cloud Storage**: Media files and model artifacts
- **Secret Manager**: Sensitive configuration

Deployment scripts:
- `infrastructure/scripts/deploy.sh`: Automated deployment
- `infrastructure/terraform/`: Infrastructure as code
- Cloud Build configs: `backend/cloudbuild.yaml`, `frontend/cloudbuild.yaml`

## Testing Notes

- **Frontend**: Jest with React Testing Library, jsdom environment
- **Backend**: pytest with pytest-asyncio for async tests
- **No existing test files found**: Test infrastructure is configured but tests need to be implemented

## API Documentation

When running in development mode:
- Backend API docs: http://localhost:8000/docs (Swagger UI)
- Backend ReDoc: http://localhost:8000/redoc
- Health check: http://localhost:8000/health

In production, interactive docs are disabled for security.

## Working with Agents

When modifying agent workflows:

1. Individual agents are in `agents/agents/` directory
2. Workflow graphs are defined in `agents/services/orchestrator.py`
3. Workflow state is managed through the `WorkflowState` dataclass
4. Compliance scoring thresholds: ≥0.9 approved, 0.7-0.9 manual review, <0.7 rejected
5. All workflows use checkpointing via `MemorySaver` for state persistence
6. Agent execution is tracked in the database via `WorkflowManager`

## Social Platform Integration

Each platform has specific requirements:
- **Meta**: Requires app approval for advanced permissions
- **TikTok**: Tokens expire every 24 hours, requires daily refresh
- **LinkedIn**: Needs Marketing Developer Platform access
- **Token Storage**: All OAuth tokens are encrypted before database storage using `backend/app/services/token_management.py`

## Development Workflow

1. **Feature Development**: Branch from main, develop locally using docker-compose
2. **Database Changes**: Create Alembic migrations for schema changes
3. **API Changes**: Update FastAPI routes and ensure OpenAPI schema is current
4. **Agent Changes**: Test workflows locally, verify LangSmith traces
5. **Frontend Changes**: Ensure type safety with TypeScript, run lint and type-check
6. **Deployment**: Push to main triggers Cloud Build for automated deployment
