#!/usr/bin/env bash
# Generates normal requests and some errors so the dashboards and logs have data.
# Usage: ./scripts/generate_traffic.sh [rounds]   (default: 60 rounds, about 1 minute)
BASE_URL="${BASE_URL:-http://localhost:8000}"
ROUNDS="${1:-60}"

echo "Sending traffic to ${BASE_URL} for ${ROUNDS} rounds..."
for i in $(seq 1 "${ROUNDS}"); do
  # Normal, successful requests
  curl -s -o /dev/null "${BASE_URL}/health"
  curl -s -o /dev/null "${BASE_URL}/units"
  curl -s -o /dev/null "${BASE_URL}/convert?category=length&value=${i}&from=km&to=mi"
  curl -s -o /dev/null "${BASE_URL}/convert?category=mass&value=${i}&from=kg&to=lb"
  curl -s -o /dev/null "${BASE_URL}/convert?category=temperature&value=${i}&from=c&to=f"

  # User mistakes: WARNING logs and 4xx responses
  if (( i % 5 == 0 )); then
    curl -s -o /dev/null "${BASE_URL}/convert?category=length&value=1&from=km&to=parsec"   # 400
    curl -s -o /dev/null "${BASE_URL}/convert?category=length&value=abc&from=km&to=mi"     # 422
  fi
  if (( i % 10 == 0 )); then
    curl -s -o /dev/null "${BASE_URL}/convert?category=temperature&value=-500&from=c&to=k" # 400
  fi

  # (5xx errors appear when the app runs with FAULT_RATE > 0)
  sleep 1
done
echo "Done."
