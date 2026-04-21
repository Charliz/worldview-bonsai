#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8001}"
ADMIN_KEY_VALUE="${ADMIN_KEY:-}"

if [[ -z "${ADMIN_KEY_VALUE}" ]]; then
  if [[ -f .env ]]; then
    ADMIN_KEY_VALUE=$(grep '^ADMIN_KEY=' .env | cut -d= -f2- || true)
  fi
fi

if [[ -z "${ADMIN_KEY_VALUE}" ]]; then
  echo "ERROR: ADMIN_KEY is not set. Export ADMIN_KEY or set it in repo-root .env" >&2
  exit 1
fi

echo "==> Health"
curl -sS "${BASE_URL}/health"
echo -e "\n"

echo "==> Packs"
curl -sS "${BASE_URL}/packs"
echo -e "\n"

echo "==> Create session"
SESSION_JSON=$(curl -sS -X POST "${BASE_URL}/sessions" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"npc_ids":["cambridge","heidelberg"]}')

echo "${SESSION_JSON}"
SESSION_ID=$(echo "${SESSION_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')

echo "==> Session ID: ${SESSION_ID}"
echo

echo "==> List artifacts"
ARTIFACTS_JSON=$(curl -sS -X GET "${BASE_URL}/sessions/${SESSION_ID}/artifacts" \
  -H "Authorization: ${ADMIN_KEY_VALUE}")
echo "${ARTIFACTS_JSON}"
echo -e "\n"

ARTIFACT_ID=$(echo "${ARTIFACTS_JSON}" | python3 -c 'import json,sys
data=json.load(sys.stdin)
items=data.get("artifacts") or []
print(items[0]["id"] if items else "")')
if [[ -z "${ARTIFACT_ID}" ]]; then
  ARTIFACT_ID="cambridge_built_for_the_few"
fi
echo "==> Artifact ID: ${ARTIFACT_ID}"
echo

echo "==> Start debate round"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "artifact_id":"'"${ARTIFACT_ID}"'",
    "action":"start",
    "user_message":"Debate whether strict discipline improves education."
  }'
echo -e "\n"

echo "==> Continue the debate"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "artifact_id":"'"${ARTIFACT_ID}"'",
    "action":"continue"
  }'
echo -e "\n"

echo "==> Counterfactual turn 1 (clarification expected)"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "artifact_id":"'"${ARTIFACT_ID}"'",
    "action":"counterfactual",
    "user_message":"What if students had smartphones?"
  }'
echo -e "\n"

echo "==> Counterfactual turn 2 (analysis expected)"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "artifact_id":"'"${ARTIFACT_ID}"'",
    "action":"counterfactual",
    "user_message":"Assume a fast written long-distance communication network available to many households."
  }'
echo -e "\n"

echo "==> Reset the artifact thread"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/arena/respond" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{
    "artifact_id":"'"${ARTIFACT_ID}"'",
    "action":"reset"
  }'
echo -e "\n"
