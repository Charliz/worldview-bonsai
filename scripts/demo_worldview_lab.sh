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

echo "==> Create Bonsai tree"
TREE_JSON=$(curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/bonsai/trees" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json" \
  -d '{"seed_thesis":"A society reveals itself through how it educates citizens."}')

echo "${TREE_JSON}"
TREE_ID=$(echo "${TREE_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tree_id"])')
ROOT_ID=$(echo "${TREE_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["root_node_id"])')
echo "==> Tree ID: ${TREE_ID}"
echo "==> Root node ID: ${ROOT_ID}"
echo

echo "==> Grow root node"
GROW_JSON=$(curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}/nodes/${ROOT_ID}/grow" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json")

echo "${GROW_JSON}"
FIRST_CHILD_ID=$(echo "${GROW_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["created_node_ids"][0])')
echo

echo "==> Poll tree evaluation"
for _ in 1 2 3 4 5 6 7 8 9 10; do
  TREE_JSON=$(curl -sS -X GET "${BASE_URL}/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}" \
    -H "Authorization: ${ADMIN_KEY_VALUE}")
  STATUS=$(echo "${TREE_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["evaluation_status"])')
  echo "evaluation_status=${STATUS}"
  if [[ "${STATUS}" != "evaluating" ]]; then
    break
  fi
  sleep 2
done
echo "${TREE_JSON}"
echo -e "\n"

echo "==> Optional flavor read"
curl -sS -X POST "${BASE_URL}/sessions/${SESSION_ID}/bonsai/trees/${TREE_ID}/nodes/${FIRST_CHILD_ID}/flavor" \
  -H "Authorization: ${ADMIN_KEY_VALUE}" \
  -H "Content-Type: application/json"
echo -e "\n"
