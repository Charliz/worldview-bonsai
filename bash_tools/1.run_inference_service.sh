set -e

export MODEL_NAME=gpt-4o-mini
cd inference_service
poetry install
poetry run uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
