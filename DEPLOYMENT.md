# AmplyAI Deployment Guide

This guide provides comprehensive instructions for deploying the AmplyAI autonomous marketing agent application on Google Cloud Platform.

## Architecture Overview

AmplyAI uses a microservice architecture deployed across GCP services:

- **Frontend**: Next.js application deployed on Cloud Run
- **Backend API**: FastAPI service deployed on Cloud Run
- **Agent Orchestration**: LangGraph-based multi-agent system deployed on GKE
- **Database**: Cloud SQL (PostgreSQL) for business data
- **Cache**: Redis for session management and caching
- **Vector Store**: Vertex AI Matching Engine for RAG system
- **AI Services**: Vertex AI for LLMs and generative models
- **Storage**: Cloud Storage for media files and model artifacts

## Prerequisites

### Required Tools

1. **Google Cloud SDK**: Install and configure gcloud CLI
2. **Terraform**: Version >= 1.0 for infrastructure as code
3. **Docker**: For building container images
4. **kubectl**: For GKE cluster management

### Required Accounts and APIs

1. **Google Cloud Project** with billing enabled
2. **GitHub Repository** for source code
3. **Social Media Developer Accounts**:
   - Meta for Business (Instagram/Facebook)
   - TikTok for Developers
   - LinkedIn Developer Program
   - Azure Cognitive Services (for computer vision)

### Environment Variables

Create a `.env` file with the following variables:

```bash
# GCP Configuration
PROJECT_ID=your-gcp-project-id
REGION=us-central1
ENVIRONMENT=production

# Social Media API Keys
META_APP_ID=your-meta-app-id
META_APP_SECRET=your-meta-app-secret
TIKTOK_CLIENT_KEY=your-tiktok-client-key
TIKTOK_CLIENT_SECRET=your-tiktok-client-secret
LINKEDIN_CLIENT_ID=your-linkedin-client-id
LINKEDIN_CLIENT_SECRET=your-linkedin-client-secret

# Computer Vision
AZURE_CV_ENDPOINT=your-azure-cv-endpoint
AZURE_CV_KEY=your-azure-cv-key

# Security
SECRET_KEY=your-app-secret-key
JWT_SECRET=your-jwt-secret
ENCRYPTION_KEY=your-32-character-encryption-key

# Monitoring
LANGSMITH_API_KEY=your-langsmith-api-key
```

## Quick Start Deployment

### Option 1: Automated Deployment Script

The fastest way to deploy AmplyAI is using the automated deployment script:

```bash
# Set required environment variables
export PROJECT_ID=your-gcp-project-id
export ENVIRONMENT=production
export REGION=us-central1

# Make the script executable
chmod +x infrastructure/scripts/deploy.sh

# Run full deployment
./infrastructure/scripts/deploy.sh deploy
```

### Option 2: Manual Step-by-Step Deployment

#### Step 1: Infrastructure Deployment

```bash
# Navigate to Terraform directory
cd infrastructure/terraform

# Initialize Terraform
terraform init

# Create terraform.tfvars
cat > terraform.tfvars <<EOF
project_id  = "your-gcp-project-id"
region      = "us-central1"
environment = "production"
EOF

# Plan and apply infrastructure
terraform plan
terraform apply
```

#### Step 2: Build and Push Container Images

```bash
# Configure Docker for GCP
gcloud auth configure-docker

# Build and push backend
docker build -t gcr.io/$PROJECT_ID/amplyai-backend:latest backend/
docker push gcr.io/$PROJECT_ID/amplyai-backend:latest

# Build and push frontend
docker build -t gcr.io/$PROJECT_ID/amplyai-frontend:latest frontend/
docker push gcr.io/$PROJECT_ID/amplyai-frontend:latest

# Build and push agents
docker build -t gcr.io/$PROJECT_ID/amplyai-agents:latest agents/
docker push gcr.io/$PROJECT_ID/amplyai-agents:latest
```

#### Step 3: Deploy to Cloud Run

```bash
# Deploy backend API
gcloud run deploy amplyai-backend \
    --image gcr.io/$PROJECT_ID/amplyai-backend:latest \
    --platform managed \
    --region $REGION \
    --allow-unauthenticated \
    --memory 2Gi \
    --cpu 1

# Deploy frontend
gcloud run deploy amplyai-frontend \
    --image gcr.io/$PROJECT_ID/amplyai-frontend:latest \
    --platform managed \
    --region $REGION \
    --allow-unauthenticated
```

#### Step 4: Deploy to GKE

```bash
# Get GKE credentials
gcloud container clusters get-credentials amplyai-agents-production --region $REGION

# Create namespace
kubectl create namespace amplyai

# Deploy agents
kubectl apply -f infrastructure/gke/agents-deployment.yaml
```

## Configuration

### Social Media Platform Setup

#### Meta (Instagram/Facebook)
1. Create a Meta for Business account
2. Create a new app in the Meta for Developers console
3. Add Instagram Basic Display and Instagram Graph API products
4. Configure OAuth redirect URIs
5. Apply for advanced permissions if needed

#### TikTok
1. Apply for TikTok for Developers account
2. Create a new app
3. Request access to TikTok API v2
4. Configure OAuth settings
5. Note: TikTok tokens expire every 24 hours and need daily refresh

#### LinkedIn
1. Create a LinkedIn Developer account
2. Create a new app
3. Apply for Marketing Developer Platform access
4. Configure OAuth redirect URIs
5. Request necessary API permissions

### Security Configuration

1. **Database Encryption**: All sensitive data is encrypted at rest using AES-256
2. **Token Management**: OAuth tokens are encrypted before storage
3. **Network Security**: Private VPC with firewall rules
4. **IAM**: Least-privilege service accounts
5. **Secrets Management**: Google Secret Manager for sensitive configuration

### Monitoring and Observability

The deployment includes comprehensive monitoring:

1. **Application Metrics**: Custom metrics for campaigns, conversions, and agent performance
2. **Infrastructure Monitoring**: GKE cluster and Cloud Run service metrics
3. **Logging**: Structured logging with Google Cloud Logging
4. **Alerting**: Automated alerts for failures and performance issues
5. **Tracing**: LangSmith integration for agent workflow tracing

## Post-Deployment Configuration

### 1. Database Setup

```bash
# Run database migrations (implement in backend)
curl -X POST "https://your-backend-url/admin/migrate" \
    -H "Authorization: Bearer $ADMIN_TOKEN"
```

### 2. Initialize Social Platforms

```bash
# Add social media platforms to database
curl -X POST "https://your-backend-url/admin/platforms" \
    -H "Content-Type: application/json" \
    -d @infrastructure/data/platforms.json
```

### 3. Set Up Monitoring Dashboards

1. Import Grafana dashboards from `infrastructure/monitoring/`
2. Configure alert policies
3. Set up notification channels

### 4. Configure CI/CD

The deployment includes Cloud Build triggers for automated deployments:

1. **Backend Trigger**: Builds and deploys on pushes to main branch
2. **Frontend Trigger**: Builds and deploys frontend on changes
3. **Agent Trigger**: Updates GKE deployments for agent changes

## Development Environment

For development, you can run a local version using Docker Compose:

```bash
# Copy environment file
cp .env.example .env

# Start development environment
docker-compose up -d

# Run database migrations
docker-compose exec backend python -m alembic upgrade head

# View logs
docker-compose logs -f
```

## Scaling Considerations

### Horizontal Scaling

1. **Cloud Run**: Automatically scales based on request volume
2. **GKE**: Horizontal Pod Autoscaler scales agent pods based on CPU/memory
3. **Database**: Cloud SQL can be scaled vertically or with read replicas

### Performance Optimization

1. **Caching**: Redis for session data and frequently accessed content
2. **CDN**: Use Cloud CDN for static frontend assets
3. **Vector Search**: Vertex AI Matching Engine provides fast similarity search
4. **Connection Pooling**: PgBouncer for database connection management

## Troubleshooting

### Common Issues

1. **Build Failures**: Check Cloud Build logs and Docker configurations
2. **Database Connection**: Verify VPC peering and firewall rules
3. **OAuth Errors**: Check redirect URIs and API permissions
4. **Agent Failures**: Review LangSmith traces and application logs

### Health Checks

```bash
# Check service health
curl https://your-backend-url/health
curl https://your-frontend-url/

# Check GKE pods
kubectl get pods -n amplyai

# Check logs
kubectl logs -f deployment/amplyai-agents -n amplyai
```

## Security Best Practices

1. **Regular Updates**: Keep dependencies and base images updated
2. **Access Control**: Use IAM roles and service accounts
3. **Network Security**: Private networks and firewall rules
4. **Data Protection**: Encryption at rest and in transit
5. **Monitoring**: Security monitoring and alerting

## Cost Optimization

1. **Preemptible Instances**: Use for non-critical workloads
2. **Auto-scaling**: Configure appropriate scaling policies
3. **Resource Limits**: Set CPU and memory limits for containers
4. **Storage Lifecycle**: Automatic cleanup of old files
5. **Monitoring**: Track costs with Google Cloud Billing alerts

## Support and Maintenance

### Monitoring URLs

- **Application**: `https://your-frontend-url`
- **API Documentation**: `https://your-backend-url/docs`
- **Health Endpoints**: `https://your-backend-url/health`
- **Metrics Dashboard**: Google Cloud Console

### Log Locations

- **Application Logs**: Google Cloud Logging
- **Agent Traces**: LangSmith dashboard
- **Infrastructure Logs**: GKE and Cloud Run logs

### Backup and Recovery

1. **Database**: Automated daily backups with point-in-time recovery
2. **Configuration**: Infrastructure as Code with Terraform
3. **Secrets**: Backed up in Secret Manager
4. **Application State**: Stateless design for easy recovery

For additional support, refer to the project documentation or contact the development team.