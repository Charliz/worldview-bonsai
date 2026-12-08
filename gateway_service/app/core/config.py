import os

ADMIN_TOKEN = os.getenv("ADMIN_KEY")
INFERENCE_SERVICE_URL = os.getenv("INFERENCE_SERVICE_URL", "http://localhost:8002")
WORLDVIEW_HTTP_TIMEOUT_SECONDS = float(
    os.getenv("WORLDVIEW_HTTP_TIMEOUT_SECONDS", "60")
)
LONDON_JUDGE_ENABLED = os.getenv("LONDON_JUDGE_ENABLED", "false").lower() == "true"
LONDON_JUDGE_BASE_URL = os.getenv(
    "LONDON_JUDGE_BASE_URL", "http://host.docker.internal:1234/v1"
)
LONDON_JUDGE_MODEL_NAME = os.getenv("LONDON_JUDGE_MODEL_NAME", "local-model")
LONDON_JUDGE_PREFIX = os.getenv(
    "LONDON_JUDGE_PREFIX", "London, 1870. A student writes: "
)
