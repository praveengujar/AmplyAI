# AmplyAI - Autonomous Marketing Agent for SMBs

A comprehensive, scalable, and secure full-stack web application that leverages multi-agent orchestration to automate and optimize paid and organic marketing efforts for Small and Mid-Size Businesses.

## Architecture Overview

- **Frontend**: Next.js 14 with React, TypeScript, and Tailwind CSS
- **Backend**: FastAPI with Python 3.11+
- **Database**: Cloud SQL (PostgreSQL) for business data, Vertex AI Matching Engine for RAG
- **Orchestration**: LangGraph for critical workflows, n8n for automation
- **Deployment**: GCP (Cloud Run for stateless services, GKE for stateful agents)
- **AI**: Vertex AI for all LLM and generative models

## Key Features

- 360-degree business profile onboarding with RAG ingestion
- Multi-agent system for content generation, audience targeting, and analytics
- Cross-platform social media connectors (Meta, TikTok, LinkedIn)
- Brand compliance audit with computer vision
- Real-time analytics and RoAS reporting
- Always-present AI assistant with internal system integration

## Security & Compliance

- AES-256 encryption at rest, TLS 1.3 in transit
- Role-Based Access Control (RBAC)
- AI security with Vertex AI protection against prompt injection
- 3-legged OAuth 2.0 for all platform integrations

## Project Structure

```
amplyai/
├── frontend/           # Next.js frontend application
├── backend/           # FastAPI backend services
├── agents/            # Multi-agent system (LangGraph)
├── infrastructure/    # GCP deployment configs
├── shared/           # Shared utilities and types
└── docs/             # Documentation
```

## Development Setup

1. Clone the repository
2. Set up the backend: `cd backend && pip install -r requirements.txt`
3. Set up the frontend: `cd frontend && npm install`
4. Configure environment variables (see .env.example files)
5. Run development servers

## Deployment

The application is designed for deployment on Google Cloud Platform:
- Frontend and APIs: Cloud Run
- Multi-agent orchestration: Google Kubernetes Engine (GKE)
- AI Services: Vertex AI