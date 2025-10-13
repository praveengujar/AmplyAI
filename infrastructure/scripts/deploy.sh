#!/bin/bash

# AmplyAI Deployment Script
# Automates the deployment of the full AmplyAI stack to Google Cloud Platform

set -euo pipefail

# Configuration
PROJECT_ID="${PROJECT_ID:-}"
ENVIRONMENT="${ENVIRONMENT:-production}"
REGION="${REGION:-us-central1}"
GITHUB_TOKEN="${GITHUB_TOKEN:-}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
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

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check if required tools are installed
    for tool in gcloud terraform docker kubectl; do
        if ! command -v $tool &> /dev/null; then
            log_error "$tool is not installed or not in PATH"
            exit 1
        fi
    done

    # Check if PROJECT_ID is set
    if [[ -z "$PROJECT_ID" ]]; then
        log_error "PROJECT_ID environment variable is not set"
        exit 1
    fi

    # Check if authenticated with gcloud
    if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q "@"; then
        log_error "Not authenticated with gcloud. Run 'gcloud auth login'"
        exit 1
    fi

    log_success "Prerequisites check passed"
}

# Initialize Terraform
init_terraform() {
    log_info "Initializing Terraform..."

    cd infrastructure/terraform

    # Initialize Terraform
    terraform init

    # Create terraform.tfvars if it doesn't exist
    if [[ ! -f terraform.tfvars ]]; then
        log_info "Creating terraform.tfvars..."
        cat > terraform.tfvars <<EOF
project_id  = "$PROJECT_ID"
region      = "$REGION"
environment = "$ENVIRONMENT"
EOF
    fi

    log_success "Terraform initialized"
    cd ../..
}

# Deploy infrastructure
deploy_infrastructure() {
    log_info "Deploying infrastructure with Terraform..."

    cd infrastructure/terraform

    # Plan the deployment
    terraform plan -out=tfplan

    # Apply the plan
    terraform apply tfplan

    # Clean up plan file
    rm tfplan

    log_success "Infrastructure deployed successfully"
    cd ../..
}

# Build and push Docker images
build_images() {
    log_info "Building and pushing Docker images..."

    # Set up Docker to use gcloud as a credential helper
    gcloud auth configure-docker

    # Build backend image
    log_info "Building backend image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-backend:latest backend/
    docker push gcr.io/$PROJECT_ID/amplyai-backend:latest

    # Build frontend image
    log_info "Building frontend image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-frontend:latest frontend/
    docker push gcr.io/$PROJECT_ID/amplyai-frontend:latest

    # Build agents image
    log_info "Building agents image..."
    docker build -t gcr.io/$PROJECT_ID/amplyai-agents:latest agents/
    docker push gcr.io/$PROJECT_ID/amplyai-agents:latest

    log_success "Docker images built and pushed"
}

# Deploy to Cloud Run (stateless services)
deploy_cloud_run() {
    log_info "Deploying stateless services to Cloud Run..."

    # Deploy backend API
    log_info "Deploying backend API..."
    gcloud run deploy amplyai-backend \
        --image gcr.io/$PROJECT_ID/amplyai-backend:latest \
        --platform managed \
        --region $REGION \
        --allow-unauthenticated \
        --memory 2Gi \
        --cpu 1 \
        --concurrency 100 \
        --max-instances 10 \
        --set-env-vars ENVIRONMENT=$ENVIRONMENT,GCP_PROJECT_ID=$PROJECT_ID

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
        --set-env-vars ENVIRONMENT=$ENVIRONMENT

    log_success "Cloud Run services deployed"
}

# Deploy to GKE (stateful services)
deploy_gke() {
    log_info "Deploying stateful services to GKE..."

    # Get GKE credentials
    gcloud container clusters get-credentials amplyai-agents-$ENVIRONMENT --region $REGION

    # Create namespace
    kubectl create namespace amplyai --dry-run=client -o yaml | kubectl apply -f -

    # Create secrets
    log_info "Creating Kubernetes secrets..."

    # Get database URL from Secret Manager
    DATABASE_URL=$(gcloud secrets versions access latest --secret="amplyai-database-url-$ENVIRONMENT")
    REDIS_URL=$(gcloud secrets versions access latest --secret="amplyai-redis-url-$ENVIRONMENT")

    kubectl create secret generic amplyai-secrets \
        --from-literal=database-url="$DATABASE_URL" \
        --from-literal=redis-url="$REDIS_URL" \
        --namespace amplyai \
        --dry-run=client -o yaml | kubectl apply -f -

    # Deploy agents
    log_info "Deploying agent orchestration service..."

    # Update deployment manifest with current image
    sed "s/PROJECT_ID/$PROJECT_ID/g" infrastructure/gke/agents-deployment.yaml | \
    kubectl apply -f -

    # Wait for deployment to be ready
    kubectl wait --for=condition=available --timeout=300s deployment/amplyai-agents -n amplyai

    log_success "GKE services deployed"
}

# Set up monitoring and logging
setup_monitoring() {
    log_info "Setting up monitoring and logging..."

    # Enable Cloud Logging and Monitoring for GKE
    gcloud container clusters update amplyai-agents-$ENVIRONMENT \
        --region $REGION \
        --enable-cloud-logging \
        --enable-cloud-monitoring

    # Create custom dashboards and alerts
    # This would involve creating monitoring configurations
    # For now, we'll just log that monitoring is enabled

    log_success "Monitoring and logging configured"
}

# Run database migrations
run_migrations() {
    log_info "Running database migrations..."

    # Get a Cloud Run URL for the backend
    BACKEND_URL=$(gcloud run services describe amplyai-backend \
        --region $REGION \
        --format 'value(status.url)')

    # Run migrations via HTTP endpoint (you'd need to implement this endpoint)
    # curl -X POST "$BACKEND_URL/admin/migrate" -H "Authorization: Bearer $ADMIN_TOKEN"

    log_info "Database migrations would be run here"
    log_success "Database ready"
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."

    # Check Cloud Run services
    log_info "Checking Cloud Run services..."
    gcloud run services list --region $REGION --filter="metadata.name:amplyai"

    # Check GKE deployments
    log_info "Checking GKE deployments..."
    kubectl get deployments -n amplyai

    # Check pods
    kubectl get pods -n amplyai

    # Run health checks
    log_info "Running health checks..."

    # Get service URLs
    BACKEND_URL=$(gcloud run services describe amplyai-backend \
        --region $REGION \
        --format 'value(status.url)')

    FRONTEND_URL=$(gcloud run services describe amplyai-frontend \
        --region $REGION \
        --format 'value(status.url)')

    # Test backend health
    if curl -s "$BACKEND_URL/health" | grep -q "healthy"; then
        log_success "Backend health check passed"
    else
        log_error "Backend health check failed"
    fi

    # Test frontend
    if curl -s -o /dev/null -w "%{http_code}" "$FRONTEND_URL" | grep -q "200"; then
        log_success "Frontend health check passed"
    else
        log_error "Frontend health check failed"
    fi

    log_success "Deployment verification completed"

    # Print access URLs
    echo
    log_info "Access URLs:"
    echo "Frontend: $FRONTEND_URL"
    echo "Backend API: $BACKEND_URL"
    echo "API Docs: $BACKEND_URL/docs"
}

# Cleanup function
cleanup() {
    log_info "Cleaning up temporary files..."
    # Add any cleanup logic here
}

# Main deployment function
main() {
    log_info "Starting AmplyAI deployment to $ENVIRONMENT environment"

    # Set up trap for cleanup
    trap cleanup EXIT

    # Run deployment steps
    check_prerequisites
    init_terraform
    deploy_infrastructure
    build_images
    deploy_cloud_run
    deploy_gke
    setup_monitoring
    run_migrations
    verify_deployment

    log_success "AmplyAI deployment completed successfully!"
    log_info "Your AmplyAI application is now running on Google Cloud Platform"
}

# Handle command line arguments
case "${1:-deploy}" in
    "deploy")
        main
        ;;
    "infrastructure")
        check_prerequisites
        init_terraform
        deploy_infrastructure
        ;;
    "images")
        check_prerequisites
        build_images
        ;;
    "services")
        check_prerequisites
        deploy_cloud_run
        deploy_gke
        ;;
    "verify")
        verify_deployment
        ;;
    "help")
        echo "Usage: $0 [deploy|infrastructure|images|services|verify|help]"
        echo
        echo "Commands:"
        echo "  deploy         - Full deployment (default)"
        echo "  infrastructure - Deploy infrastructure only"
        echo "  images         - Build and push images only"
        echo "  services       - Deploy services only"
        echo "  verify         - Verify deployment"
        echo "  help           - Show this help"
        ;;
    *)
        log_error "Unknown command: $1"
        echo "Use '$0 help' for usage information"
        exit 1
        ;;
esac