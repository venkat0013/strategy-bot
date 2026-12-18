# Runs on the server. Variables are exported by the workflow before this script.
set -euo pipefail
echo "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
docker pull "$IMAGE"
docker logout ghcr.io
docker rm -f "$CONTAINER" 2>/dev/null || true
docker run -d --name "$CONTAINER" --restart unless-stopped \
  -p "$APP_PORT:8000" -v "$VOLUME:/data" \
  -e AUTH_USER -e AUTH_PASS "$IMAGE"
for i in $(seq 1 20); do
  if curl -fsS "http://localhost:$APP_PORT/healthz" >/dev/null; then
    echo "healthy"; docker image prune -f >/dev/null; exit 0
  fi
  sleep 3
done
docker logs --tail 50 "$CONTAINER"; exit 1