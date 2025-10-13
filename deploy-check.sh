#!/bin/bash

# AmplyAI Deployment Prerequisites Check
# Project ID: amplyai-474909

set -euo pipefail

PROJECT_ID="amplyai-474909"
REGION="us-central1"

echo "🚀 AmplyAI Deployment Prerequisites Check"
echo "Project ID: $PROJECT_ID"
echo "Region: $REGION"
echo "=========================================="

# Check if required tools are installed
echo "Checking required tools..."

check_tool() {
    if command -v $1 &> /dev/null; then
        echo "✅ $1 is installed"
        if [ "$1" = "gcloud" ]; then
            echo "   Version: $(gcloud version --format='value(Google Cloud SDK)')"
        elif [ "$1" = "terraform" ]; then
            echo "   Version: $(terraform version | head -n1)"
        elif [ "$1" = "docker" ]; then
            echo "   Version: $(docker --version)"
        elif [ "$1" = "kubectl" ]; then
            echo "   Version: $(kubectl version --client=true --output=yaml | grep gitVersion | cut -d'"' -f4)"
        fi
    else
        echo "❌ $1 is not installed or not in PATH"
        echo "   Please install $1 before proceeding"
        exit 1
    fi
}

check_tool "gcloud"
check_tool "terraform"
check_tool "docker"
check_tool "kubectl"

echo ""
echo "Checking GCP authentication..."

# Check if authenticated with gcloud
if gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q "@"; then
    ACTIVE_ACCOUNT=$(gcloud auth list --filter=status:ACTIVE --format="value(account)")
    echo "✅ Authenticated with gcloud as: $ACTIVE_ACCOUNT"
else
    echo "❌ Not authenticated with gcloud"
    echo "   Please run: gcloud auth login"
    exit 1
fi

echo ""
echo "Checking project access..."

# Check if the project exists and we have access
if gcloud projects describe $PROJECT_ID &> /dev/null; then
    echo "✅ Project $PROJECT_ID exists and is accessible"

    # Set the project as default
    gcloud config set project $PROJECT_ID
    echo "✅ Set $PROJECT_ID as the default project"
else
    echo "❌ Cannot access project $PROJECT_ID"
    echo "   Please ensure:"
    echo "   1. The project ID is correct"
    echo "   2. You have the necessary permissions"
    echo "   3. The project has billing enabled"
    exit 1
fi

echo ""
echo "Checking billing status..."

# Check if billing is enabled
BILLING_ACCOUNT=$(gcloud billing projects describe $PROJECT_ID --format="value(billingAccountName)" 2>/dev/null || echo "")
if [ -n "$BILLING_ACCOUNT" ]; then
    echo "✅ Billing is enabled for project $PROJECT_ID"
else
    echo "⚠️  Billing status unclear or not enabled"
    echo "   Please ensure billing is enabled for the project"
fi

echo ""
echo "Checking required APIs..."

# List of required APIs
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
)

for api in "${REQUIRED_APIS[@]}"; do
    if gcloud services list --enabled --filter="name:$api" --format="value(name)" | grep -q "$api"; then
        echo "✅ $api is enabled"
    else
        echo "⚠️  $api is not enabled - will be enabled during deployment"
    fi
done

echo ""
echo "Docker configuration check..."

# Check if Docker is running
if docker info &> /dev/null; then
    echo "✅ Docker is running"
else
    echo "❌ Docker is not running"
    echo "   Please start Docker before proceeding"
    exit 1
fi

echo ""
echo "=========================================="
echo "✅ Prerequisites check completed successfully!"
echo ""
echo "Next steps:"
echo "1. Configure environment variables"
echo "2. Run the deployment script"
echo ""
echo "To proceed with deployment, run:"
echo "   chmod +x infrastructure/scripts/deploy.sh"
echo "   PROJECT_ID=$PROJECT_ID ./infrastructure/scripts/deploy.sh deploy"