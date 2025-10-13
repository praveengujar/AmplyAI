"""
AmplyAI Multi-Agent Orchestration Service
LangGraph-based agent coordination for marketing automation
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import structlog

from core.config import AgentConfig
from core.database import engine, Base
from core.logging import setup_logging
from api.routes import workflows, agents, orchestration
from services.orchestrator import AgentOrchestrator

# Initialize logging
setup_logging()
logger = structlog.get_logger()

# Global orchestrator instance
orchestrator = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    global orchestrator

    logger.info("Starting AmplyAI Agent Service")

    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Initialize agent orchestrator
    orchestrator = AgentOrchestrator()
    await orchestrator.initialize()

    # Store orchestrator in app state
    app.state.orchestrator = orchestrator

    yield

    # Cleanup
    if orchestrator:
        await orchestrator.shutdown()

    logger.info("Shutting down AmplyAI Agent Service")

# Initialize FastAPI app
app = FastAPI(
    title="AmplyAI Agent Service",
    description="Multi-Agent Orchestration API for Marketing Automation",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if AgentConfig.ENVIRONMENT == "development" else None,
    redoc_url="/redoc" if AgentConfig.ENVIRONMENT == "development" else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=AgentConfig.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint for load balancers"""
    return {
        "status": "healthy",
        "service": "amplyai-agents",
        "orchestrator_ready": orchestrator is not None if 'orchestrator' in locals() else False
    }

# Include routers
app.include_router(workflows.router, prefix="/api/v1/workflows", tags=["Workflows"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["Agents"])
app.include_router(orchestration.router, prefix="/api/v1/orchestration", tags=["Orchestration"])

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "AmplyAI Agent Service",
        "version": "1.0.0",
        "docs": "/docs" if AgentConfig.ENVIRONMENT == "development" else "Contact support"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=AgentConfig.ENVIRONMENT == "development"
    )