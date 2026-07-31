# deploy/cloudrun.md — Backend deploy notes

## Build & push (Artifact Registry)

```bash
# From repo root
export PROJECT_ID=your-gcp-project
export REGION=us-central1
export REPO=cliffhanger

gcloud artifacts repositories create $REPO --repository-format=docker --location=$REGION || true
gcloud auth configure-docker ${REGION}-docker.pkg.dev

docker build -t ${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/api:latest ./backend
docker push ${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/api:latest
```

## Deploy to Cloud Run

```bash
gcloud run deploy cliffhanger-api \
  --image ${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/api:latest \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 1Gi \
  --cpu 1 \
  --timeout 300 \
  --set-env-vars "CLICKHOUSE_HOST=YOUR_CH_HOST,CLICKHOUSE_PORT=8443,CLICKHOUSE_USER=default,CLICKHOUSE_SECURE=true,CLICKHOUSE_DATABASE=default,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=us-central1,GEMINI_MODEL=gemini-2.5-pro,USE_MCP=true,CORS_ORIGINS=https://YOUR_VERCEL_URL" \
  --set-secrets "CLICKHOUSE_PASSWORD=clickhouse-password:latest"
```

Bind address is already `0.0.0.0:$PORT` via the Dockerfile `CMD`.

## Secrets

```bash
echo -n "YOUR_CLICKHOUSE_PASSWORD" | gcloud secrets create clickhouse-password --data-file=-
gcloud secrets add-iam-policy-binding clickhouse-password \
  --member="serviceAccount:YOUR_CLOUD_RUN_SA" \
  --role="roles/secretmanager.secretAccessor"
```

Grant the Cloud Run service account **Vertex AI User** so Gemini works without a JSON key file.

## Vercel frontend

1. Push the repo to GitHub (public).
2. Import in Vercel → set **Root Directory** to `frontend`.
3. Environment variable:
   - `NEXT_PUBLIC_API_URL` = `https://YOUR-CLOUD-RUN-URL` (no trailing slash)
4. Deploy. CORS on the API already allows origins from `CORS_ORIGINS` (set your Vercel domain there too).

```bash
# Or CLI
cd frontend
npx vercel --prod
```
