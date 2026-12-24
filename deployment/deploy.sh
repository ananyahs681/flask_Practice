#!/usr/bin/env bash

set -Eeuo pipefail

IMAGE_URI="${1:?Docker image URI is required}"
AWS_REGION="${2:-ap-south-1}"

CONTAINER_NAME="flask-student-app"
NETWORK_NAME="student-network"
ENV_FILE="/opt/flask-cicd/app.env"
REGISTRY="${IMAGE_URI%%/*}"

echo "========================================"
echo "Starting Flask application deployment"
echo "Image: $IMAGE_URI"
echo "========================================"

echo "[1/6] Validating deployment prerequisites"

test -r "$ENV_FILE"
docker network inspect "$NETWORK_NAME" > /dev/null

docker exec flask-student-mongodb \
  mongosh --quiet --eval 'db.adminCommand({ping: 1})'

echo "[2/6] Authenticating with Amazon ECR"

aws ecr get-login-password --region "$AWS_REGION" |
  docker login --username AWS \
  --password-stdin "$REGISTRY"

echo "[3/6] Pulling the new Docker image"

docker pull "$IMAGE_URI"

echo "[4/6] Replacing the application container"

if docker container inspect "$CONTAINER_NAME" > /dev/null 2>&1; then
  docker stop "$CONTAINER_NAME"
  docker rm "$CONTAINER_NAME"
fi

docker run -d \
  --name "$CONTAINER_NAME" \
  --network "$NETWORK_NAME" \
  --env-file "$ENV_FILE" \
  -p 5000:5000 \
  --restart unless-stopped \
  "$IMAGE_URI"

echo "[5/6] Verifying application health"

for attempt in $(seq 1 15); do
  if curl --fail --silent --show-error \
    --max-time 8 \
    "http://localhost:5000/health"; then

    echo
    echo "[6/6] Deployment successful"

    docker ps --filter "name=$CONTAINER_NAME"

    exit 0
  fi

  echo "Health check attempt $attempt/15 failed"
  sleep 5
done

echo "ERROR: Application health verification failed"

docker logs --tail 50 "$CONTAINER_NAME" || true

exit 1
