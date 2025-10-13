#!/bin/bash

# AmplyAI Deployment Script for project amplyai-474909
# Automated deployment to Google Cloud Platform

set -euo pipefail

# Project Configuration
PROJECT_ID="amplyai-474909"
REGION="us-central1"
ENVIRONMENT="production"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_step() {
    echo -e "${PURPLE}[STEP]${NC} $1"
}

# Generate secure random keys
generate_secret() {
    openssl rand -base64 32
}

# Main deployment function
deploy_amplyai() {
    log_info "🚀 Starting AmplyAI deployment to project: $PROJECT_ID"
    log_info "Environment: $ENVIRONMENT"
    log_info "Region: $REGION"
    echo ""

    # Step 1: Set up GCP project
    log_step "1/10 Setting up GCP project and authentication"
    gcloud config set project $PROJECT_ID
    log_success "Project set to $PROJECT_ID"

    # Step 2: Enable required APIs
    log_step "2/10 Enabling required Google Cloud APIs"
    log_info "This may take a few minutes..."

    REQUIRED_APIS=(
        "compute.googleapis.com"
        "container.googleapis.com"
        "cloudbuild.googleapis.com"
        "run.googleapis.com"
        "sqladmin.googleapis.com"
        "redis.googleapis.com"
        "secretmanager.googleapis.com"
        "aiplatform.googleapis.com"
        "vision.googleapis.com"
        "storage.googleapis.com"
        "logging.googleapis.com"
        "monitoring.googleapis.com"
        "servicenetworking.googleapis.com"
    )

    for api in "${REQUIRED_APIS[@]}"; do
        log_info "Enabling $api..."
        gcloud services enable $api --quiet
    done

    log_success "All required APIs enabled"

    # Step 3: Generate and store secrets
    log_step "3/10 Generating and storing application secrets"

    SECRET_KEY=$(generate_secret)
    JWT_SECRET=$(generate_secret)
    ENCRYPTION_KEY=$(openssl rand -base64 32 | head -c 32)

    # Create secrets in Secret Manager
    echo "$SECRET_KEY" | gcloud secrets create amplyai-secret-key --data-file=-
    echo "$JWT_SECRET" | gcloud secrets create amplyai-jwt-secret --data-file=-
    echo "$ENCRYPTION_KEY" | gcloud secrets create amplyai-encryption-key --data-file=-

    log_success "Application secrets generated and stored in Secret Manager"

    # Step 4: Initialize Terraform
    log_step "4/10 Initializing Terraform infrastructure"
    cd infrastructure/terraform

    terraform init

    log_success "Terraform initialized"

    # Step 5: Deploy infrastructure
    log_step "5/10 Deploying infrastructure with Terraform"
    log_info "This will create VPC, Cloud SQL, Redis, GKE cluster, and storage..."

    terraform plan -out=tfplan
    terraform apply tfplan
    rm tfplan

    log_success "Infrastructure deployed successfully"
    cd ../..

    # Step 6: Configure Docker
    log_step "6/10 Configuring Docker for Google Container Registry"
    gcloud auth configure-docker --quiet

    # Step 7: Build and push images
    log_step "7/10 Building and pushing container images"

    log_info "Building backend image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-backend:latest backend/
    docker push gcr.io/$PROJECT_ID/amplyai-backend:latest

    log_info "Building frontend image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-frontend:latest frontend/
    docker push gcr.io/$PROJECT_ID/amplyai-frontend:latest

    log_info "Building agents image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-agents:latest agents/
    docker push gcr.io/$PROJECT_ID/amplyai-agents:latest

    log_success "All container images built and pushed"

    # Step 8: Deploy to Cloud Run
    log_step "8/10 Deploying services to Cloud Run"

    # Get database and Redis URLs from Terraform outputs
    DATABASE_URL=$(terraform -chdir=infrastructure/terraform output -raw database_connection_string 2>/dev/null || echo "")
    REDIS_URL=$(terraform -chdir=infrastructure/terraform output -raw redis_connection_string 2>/dev/null || echo "")

    # Deploy backend
    log_info "Deploying backend API..."
    gcloud run deploy amplyai-backend \
        --image gcr.io/$PROJECT_ID/amplyai-backend:latest \
        --platform managed \
        --region $REGION \
        --allow-unauthenticated \
        --memory 2Gi \
        --cpu 2 \
        --concurrency 100 \
        --max-instances 10 \
        --set-env-vars "ENVIRONMENT=$ENVIRONMENT,GCP_PROJECT_ID=$PROJECT_ID,VERTEX_AI_LOCATION=$REGION" \
        --set-secrets "SECRET_KEY=amplyai-secret-key:latest,JWT_SECRET=amplyai-jwt-secret:latest,ENCRYPTION_KEY=amplyai-encryption-key:latest" \
        --quiet

    # Get backend URL
    BACKEND_URL=$(gcloud run services describe amplyai-backend --region $REGION --format 'value(status.url)')

    # Deploy frontend
    log_info "Deploying frontend..."
    gcloud run deploy amplyai-frontend \
        --image gcr.io/$PROJECT_ID/amplyai-frontend:latest \
        --platform managed \
        --region $REGION \
        --allow-unauthenticated \
        --memory 1Gi \
        --cpu 1 \
        --concurrency 200 \
        --max-instances 5 \
        --set-env-vars "NEXT_PUBLIC_API_URL=$BACKEND_URL,NEXT_PUBLIC_ENVIRONMENT=$ENVIRONMENT" \
        --quiet

    FRONTEND_URL=$(gcloud run services describe amplyai-frontend --region $REGION --format 'value(status.url)')

    log_success "Cloud Run services deployed successfully"

    # Step 9: Deploy to GKE
    log_step "9/10 Deploying multi-agent system to GKE"

    # Get GKE credentials
    gcloud container clusters get-credentials amplyai-agents-$ENVIRONMENT --region $REGION

    # Create namespace
    kubectl create namespace amplyai --dry-run=client -o yaml | kubectl apply -f -

    # Create Kubernetes secrets
    kubectl create secret generic amplyai-secrets \
        --from-literal=secret-key="$SECRET_KEY" \
        --from-literal=jwt-secret="$JWT_SECRET" \
        --from-literal=encryption-key="$ENCRYPTION_KEY" \
        --namespace amplyai \
        --dry-run=client -o yaml | kubectl apply -f -

    # Update and deploy agents
    sed "s/PROJECT_ID/$PROJECT_ID/g" infrastructure/gke/agents-deployment.yaml | \
    kubectl apply -f -

    # Wait for deployment
    kubectl wait --for=condition=available --timeout=300s deployment/amplyai-agents -n amplyai

    log_success "Multi-agent system deployed to GKE"

    # Step 10: Verify deployment
    log_step "10/10 Verifying deployment and running health checks"

    # Test backend health
    log_info "Testing backend health..."
    if curl -s "$BACKEND_URL/health" | grep -q "healthy"; then
        log_success "✅ Backend health check passed"
    else
        log_warning "⚠️  Backend health check failed"
    fi

    # Test frontend
    log_info "Testing frontend..."
    FRONTEND_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$FRONTEND_URL")
    if [ "$FRONTEND_STATUS" = "200" ]; then
        log_success "✅ Frontend health check passed"
    else
        log_warning "⚠️  Frontend returned status: $FRONTEND_STATUS"
    fi

    # Check GKE pods
    log_info "Checking GKE pods..."
    kubectl get pods -n amplyai

    echo ""
    echo "🎉 AmplyAI deployment completed successfully!"
    echo ""
    echo "Access URLs:"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "🌐 Frontend Application: $FRONTEND_URL"
    echo "🔗 Backend API: $BACKEND_URL"
    echo "📚 API Documentation: $BACKEND_URL/docs"
    echo "🏥 Health Check: $BACKEND_URL/health"
    echo ""
    echo "Next Steps:"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "1. Configure social media API credentials in Secret Manager"
    echo "2. Set up computer vision services (Azure CV)"
    echo "3. Configure monitoring and alerting"
    echo "4. Set up custom domain (optional)"
    echo ""
    echo "For detailed configuration, see DEPLOYMENT.md"
}

# Handle errors
handle_error() {
    log_error "Deployment failed at step: $1"
    log_error "Check the logs above for details"
    exit 1
}

# Run preflight checks
preflight_checks() {
    log_info "Running preflight checks..."

    # Check tools
    for tool in gcloud terraform docker kubectl; do
        if ! command -v $tool &> /dev/null; then
            log_error "$tool is not installed or not in PATH"
            exit 1
        fi
    done

    # Check authentication
    if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q "@"; then
        log_error "Not authenticated with gcloud. Run 'gcloud auth login'"
        exit 1
    fi

    # Check Docker
    if ! docker info &> /dev/null; then
        log_error "Docker is not running. Please start Docker"
        exit 1
    fi

    log_success "Preflight checks passed"
}

# Main execution
main() {
    echo "🚀 AmplyAI Deployment Script"
    echo "Project: $PROJECT_ID"
    echo "Environment: $ENVIRONMENT"
    echo "Region: $REGION"
    echo "================================"
    echo ""

    preflight_checks
    deploy_amplyai
}

# Handle command line arguments
case "${1:-deploy}" in
    "deploy"|"")
        main
        ;;
    "check")
        preflight_checks
        log_success "All checks passed! Ready for deployment."
        ;;
    "help")
        echo "Usage: $0 [deploy|check|help]"
        echo ""
        echo "Commands:"
        echo "  deploy (default) - Full deployment"
        echo "  check           - Run preflight checks only"
        echo "  help            - Show this help"
        ;;
    *)
        log_error "Unknown command: $1"
        echo "Use '$0 help' for usage information"
        exit 1
        ;;
esac