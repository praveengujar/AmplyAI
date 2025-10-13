# 🚀 Deploy AmplyAI to amplyai-474909 - IMMEDIATE ACTION GUIDE

## Prerequisites Setup (5 minutes)

### 1. Install Required Tools

**macOS (using Homebrew):**
```bash
# Install Homebrew if not already installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install required tools
brew install --cask google-cloud-sdk
brew install terraform docker kubectl
```

**Windows:**
```powershell
# Install using Chocolatey
choco install googlecloudsdk terraform docker-desktop kubernetes-cli
```

**Linux (Ubuntu/Debian):**
```bash
# Google Cloud SDK
curl https://sdk.cloud.google.com | bash
exec -l $SHELL

# Terraform
wget -O- https://apt.releases.hashicorp.com/gpg | gpg --dearmor | sudo tee /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install terraform

# Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
```

### 2. Authenticate with Google Cloud

```bash
# Login to Google Cloud
gcloud auth login

# Set your project
gcloud config set project amplyai-474909

# Enable application default credentials
gcloud auth application-default login
```

## 🎯 AUTOMATED DEPLOYMENT (15-20 minutes)

### Option A: One-Command Deployment

```bash
# Navigate to project directory
cd /Users/pgujar/Documents/Projects/ApmlyAI

# Make script executable
chmod +x deploy-amplyai.sh

# Run complete deployment
./deploy-amplyai.sh deploy
```

### Option B: Step-by-Step Deployment

If you prefer to see each step:

#### Step 1: Enable APIs (2-3 minutes)
```bash
gcloud services enable \
  compute.googleapis.com \
  container.googleapis.com \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  sqladmin.googleapis.com \
  redis.googleapis.com \
  secretmanager.googleapis.com \
  aiplatform.googleapis.com \
  vision.googleapis.com \
  storage.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  servicenetworking.googleapis.com
```

#### Step 2: Generate and Store Secrets (1 minute)
```bash
# Generate secure keys
SECRET_KEY=$(openssl rand -base64 32)
JWT_SECRET=$(openssl rand -base64 32)
ENCRYPTION_KEY=$(openssl rand -base64 32 | head -c 32)

# Store in Secret Manager
echo "$SECRET_KEY" | gcloud secrets create amplyai-secret-key --data-file=-
echo "$JWT_SECRET" | gcloud secrets create amplyai-jwt-secret --data-file=-
echo "$ENCRYPTION_KEY" | gcloud secrets create amplyai-encryption-key --data-file=-
```

#### Step 3: Deploy Infrastructure (8-12 minutes)
```bash
cd infrastructure/terraform
terraform init
terraform plan
terraform apply -auto-approve
cd ../..
```

#### Step 4: Configure Docker (30 seconds)
```bash
gcloud auth configure-docker
```

#### Step 5: Build and Push Images (5-8 minutes)
```bash
# Build backend
docker build -t gcr.io/amplyai-474909/amplyai-backend:latest backend/
docker push gcr.io/amplyai-474909/amplyai-backend:latest

# Build frontend
docker build -t gcr.io/amplyai-474909/amplyai-frontend:latest frontend/
docker push gcr.io/amplyai-474909/amplyai-frontend:latest

# Build agents
docker build -t gcr.io/amplyai-474909/amplyai-agents:latest agents/
docker push gcr.io/amplyai-474909/amplyai-agents:latest
```

#### Step 6: Deploy to Cloud Run (2-3 minutes)
```bash
# Deploy backend
gcloud run deploy amplyai-backend \
  --image gcr.io/amplyai-474909/amplyai-backend:latest \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --set-env-vars "ENVIRONMENT=production,GCP_PROJECT_ID=amplyai-474909,VERTEX_AI_LOCATION=us-central1" \
  --set-secrets "SECRET_KEY=amplyai-secret-key:latest,JWT_SECRET=amplyai-jwt-secret:latest,ENCRYPTION_KEY=amplyai-encryption-key:latest"

# Get backend URL
BACKEND_URL=$(gcloud run services describe amplyai-backend --region us-central1 --format 'value(status.url)')

# Deploy frontend
gcloud run deploy amplyai-frontend \
  --image gcr.io/amplyai-474909/amplyai-frontend:latest \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --set-env-vars "NEXT_PUBLIC_API_URL=$BACKEND_URL,NEXT_PUBLIC_ENVIRONMENT=production"
```

#### Step 7: Deploy to GKE (3-5 minutes)
```bash
# Get credentials
gcloud container clusters get-credentials amplyai-agents-production --region us-central1

# Create namespace
kubectl create namespace amplyai

# Create secrets
kubectl create secret generic amplyai-secrets \
  --from-literal=secret-key="$SECRET_KEY" \
  --from-literal=jwt-secret="$JWT_SECRET" \
  --from-literal=encryption-key="$ENCRYPTION_KEY" \
  --namespace amplyai

# Deploy agents
sed "s/PROJECT_ID/amplyai-474909/g" infrastructure/gke/agents-deployment.yaml | kubectl apply -f -

# Wait for deployment
kubectl wait --for=condition=available --timeout=300s deployment/amplyai-agents -n amplyai
```

#### Step 8: Verify Deployment (1 minute)
```bash
# Get URLs
FRONTEND_URL=$(gcloud run services describe amplyai-frontend --region us-central1 --format 'value(status.url)')
BACKEND_URL=$(gcloud run services describe amplyai-backend --region us-central1 --format 'value(status.url)')

# Test services
curl "$BACKEND_URL/health"
curl -I "$FRONTEND_URL"

echo "🎉 Deployment Complete!"
echo "Frontend: $FRONTEND_URL"
echo "Backend: $BACKEND_URL"
echo "API Docs: $BACKEND_URL/docs"
```

## 🔧 TROUBLESHOOTING

### Common Issues:

1. **"Permission denied" errors**
   ```bash
   # Ensure you have necessary IAM roles
   gcloud projects add-iam-policy-binding amplyai-474909 \
     --member="user:$(gcloud config get-value account)" \
     --role="roles/owner"
   ```

2. **"Billing not enabled"**
   - Go to [GCP Billing Console](https://console.cloud.google.com/billing)
   - Link a billing account to project amplyai-474909

3. **Docker build failures**
   ```bash
   # Ensure Docker is running
   docker --version
   sudo systemctl start docker  # Linux
   # or restart Docker Desktop on macOS/Windows
   ```

4. **Terraform state issues**
   ```bash
   cd infrastructure/terraform
   terraform init -reconfigure
   ```

## 📊 MONITORING YOUR DEPLOYMENT

### Real-time Monitoring URLs:
- **Cloud Console**: https://console.cloud.google.com/welcome?project=amplyai-474909
- **Cloud Run**: https://console.cloud.google.com/run?project=amplyai-474909
- **GKE**: https://console.cloud.google.com/kubernetes?project=amplyai-474909
- **Logs**: https://console.cloud.google.com/logs/query?project=amplyai-474909

### Health Check Commands:
```bash
# Check Cloud Run services
gcloud run services list --region us-central1

# Check GKE pods
kubectl get pods -n amplyai

# Check logs
gcloud logs read "resource.type=cloud_run_revision" --limit 50
```

## 🎯 IMMEDIATE NEXT STEPS

After successful deployment:

1. **Configure Social Media APIs** (required for full functionality)
2. **Set up monitoring alerts**
3. **Configure custom domain** (optional)
4. **Test the complete workflow**

## 🆘 SUPPORT

If you encounter any issues:
1. Check the deployment logs in Cloud Console
2. Review error messages in the terminal output
3. Refer to DEPLOYMENT.md for detailed troubleshooting
4. Check the deployment status dashboard: deployment-status.html

---

**🚀 Ready to deploy? Run the automated script:**
```bash
cd /Users/pgujar/Documents/Projects/ApmlyAI
chmod +x deploy-amplyai.sh
./deploy-amplyai.sh deploy
```