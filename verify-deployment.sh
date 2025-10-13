#!/bin/bash

# AmplyAI Deployment Verification Script
# Project: amplyai-474909

set -euo pipefail

PROJECT_ID="amplyai-474909"
REGION="us-central1"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🔍 AmplyAI Deployment Verification${NC}"
echo "Project: $PROJECT_ID"
echo "Region: $REGION"
echo "================================"
echo ""

# Check Cloud Run services
echo -e "${BLUE}Checking Cloud Run services...${NC}"

BACKEND_URL=""
FRONTEND_URL=""

if gcloud run services describe amplyai-backend --region $REGION &>/dev/null; then
    BACKEND_URL=$(gcloud run services describe amplyai-backend --region $REGION --format 'value(status.url)')
    echo -e "${GREEN}✅ Backend service deployed: $BACKEND_URL${NC}"
else
    echo -e "${RED}❌ Backend service not found${NC}"
fi

if gcloud run services describe amplyai-frontend --region $REGION &>/dev/null; then
    FRONTEND_URL=$(gcloud run services describe amplyai-frontend --region $REGION --format 'value(status.url)')
    echo -e "${GREEN}✅ Frontend service deployed: $FRONTEND_URL${NC}"
else
    echo -e "${RED}❌ Frontend service not found${NC}"
fi

echo ""

# Check GKE cluster and pods
echo -e "${BLUE}Checking GKE cluster...${NC}"

if gcloud container clusters describe amplyai-agents-production --region $REGION &>/dev/null; then
    echo -e "${GREEN}✅ GKE cluster exists${NC}"

    # Get credentials and check pods
    gcloud container clusters get-credentials amplyai-agents-production --region $REGION --quiet

    if kubectl get namespace amplyai &>/dev/null; then
        echo -e "${GREEN}✅ AmplyAI namespace exists${NC}"

        PODS=$(kubectl get pods -n amplyai --no-headers 2>/dev/null | wc -l)
        RUNNING_PODS=$(kubectl get pods -n amplyai --no-headers 2>/dev/null | grep Running | wc -l)

        echo -e "${GREEN}✅ Pods: $RUNNING_PODS/$PODS running${NC}"

        if [ "$RUNNING_PODS" -gt 0 ]; then
            kubectl get pods -n amplyai
        fi
    else
        echo -e "${RED}❌ AmplyAI namespace not found${NC}"
    fi
else
    echo -e "${RED}❌ GKE cluster not found${NC}"
fi

echo ""

# Health checks
echo -e "${BLUE}Running health checks...${NC}"

if [ -n "$BACKEND_URL" ]; then
    echo "Testing backend health..."
    if curl -s "$BACKEND_URL/health" | grep -q "healthy"; then
        echo -e "${GREEN}✅ Backend health check passed${NC}"
    else
        echo -e "${YELLOW}⚠️  Backend health check failed or incomplete${NC}"
    fi

    echo "Testing backend API..."
    STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$BACKEND_URL/")
    if [ "$STATUS" = "200" ]; then
        echo -e "${GREEN}✅ Backend API responding (HTTP $STATUS)${NC}"
    else
        echo -e "${YELLOW}⚠️  Backend API returned HTTP $STATUS${NC}"
    fi
fi

if [ -n "$FRONTEND_URL" ]; then
    echo "Testing frontend..."
    STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$FRONTEND_URL")
    if [ "$STATUS" = "200" ]; then
        echo -e "${GREEN}✅ Frontend responding (HTTP $STATUS)${NC}"
    else
        echo -e "${YELLOW}⚠️  Frontend returned HTTP $STATUS${NC}"
    fi
fi

echo ""

# Check infrastructure components
echo -e "${BLUE}Checking infrastructure components...${NC}"

# Cloud SQL
if gcloud sql instances list --filter="name~amplyai" --format="value(name)" | grep -q amplyai; then
    echo -e "${GREEN}✅ Cloud SQL instance exists${NC}"
else
    echo -e "${RED}❌ Cloud SQL instance not found${NC}"
fi

# Redis
if gcloud redis instances list --region $REGION --filter="displayName~amplyai" --format="value(displayName)" | grep -q amplyai; then
    echo -e "${GREEN}✅ Redis instance exists${NC}"
else
    echo -e "${RED}❌ Redis instance not found${NC}"
fi

# Secrets
echo "Checking secrets..."
SECRETS_COUNT=$(gcloud secrets list --filter="name~amplyai" --format="value(name)" | wc -l)
echo -e "${GREEN}✅ Found $SECRETS_COUNT AmplyAI secrets${NC}"

# Storage bucket
if gsutil ls -p $PROJECT_ID | grep -q amplyai; then
    echo -e "${GREEN}✅ Storage bucket exists${NC}"
else
    echo -e "${YELLOW}⚠️  Storage bucket not found${NC}"
fi

echo ""

# Summary
echo -e "${BLUE}📋 Deployment Summary${NC}"
echo "================================"

if [ -n "$FRONTEND_URL" ] && [ -n "$BACKEND_URL" ]; then
    echo -e "${GREEN}🎉 AmplyAI successfully deployed!${NC}"
    echo ""
    echo "Access URLs:"
    echo "🌐 Frontend: $FRONTEND_URL"
    echo "🔗 Backend API: $BACKEND_URL"
    echo "📚 API Docs: $BACKEND_URL/docs"
    echo "🏥 Health Check: $BACKEND_URL/health"
    echo ""
    echo "Management URLs:"
    echo "☁️  Cloud Run Console: https://console.cloud.google.com/run?project=$PROJECT_ID"
    echo "🎯 GKE Console: https://console.cloud.google.com/kubernetes?project=$PROJECT_ID"
    echo "📋 Logs: https://console.cloud.google.com/logs?project=$PROJECT_ID"
    echo ""
    echo -e "${YELLOW}Next Steps:${NC}"
    echo "1. Configure social media API credentials"
    echo "2. Set up computer vision services"
    echo "3. Test the complete workflow"
    echo "4. Configure monitoring alerts"
else
    echo -e "${RED}❌ Deployment incomplete${NC}"
    echo "Some services are missing. Check the logs above."
fi

echo ""
echo -e "${BLUE}Verification complete!${NC}"