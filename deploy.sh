#!/bin/bash
set -e

# Configuration
PROJECT_ID="${GCP_PROJECT_ID:-your-project-id}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="options-explorer"

echo "Deploying to Google Cloud Run..."
echo "Project: $PROJECT_ID"
echo "Region: $REGION"
echo "Service: $SERVICE_NAME"

# Build and deploy in one command
/Users/parviz.deyhim/Downloads/google-cloud-sdk/bin/gcloud run deploy $SERVICE_NAME \
  --source . \
  --project $PROJECT_ID \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --set-env-vars "ALPHA_VANTAGE_API_KEY=${ALPHA_VANTAGE_API_KEY}" \
  --memory 512Mi \
  --timeout 300

echo "Deployment complete!"
echo "Run '/Users/parviz.deyhim/Downloads/google-cloud-sdk/bin/gcloud run services describe $SERVICE_NAME --region $REGION --format=\"value(status.url)\"' to get the URL"
