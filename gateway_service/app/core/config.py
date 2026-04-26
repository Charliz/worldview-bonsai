import os

DATABASE_URL = "postgresql://user:password@postgres/dbname"
ADMIN_TOKEN = os.getenv("ADMIN_KEY")
RATE_LIMIT = 5  # max requests per minute
RATE_LIMIT_KEY_PREFIX = "rate_limit"
INFERENCE_SERVICE_URL = os.getenv("INFERENCE_SERVICE_URL")
WORLDVIEW_MODEL = os.getenv("WORLDVIEW_MODEL", "gpt-4o-mini")
WORLDVIEW_HTTP_TIMEOUT_SECONDS = float(os.getenv("WORLDVIEW_HTTP_TIMEOUT_SECONDS", "60"))
WORLDVIEW_NPC_MAX_TOKENS = int(os.getenv("WORLDVIEW_NPC_MAX_TOKENS", "350"))
WORLDVIEW_CLARIFICATION_MAX_TOKENS = int(
    os.getenv("WORLDVIEW_CLARIFICATION_MAX_TOKENS", "250")
)
WORLDVIEW_MODERATOR_MAX_TOKENS = int(
    os.getenv("WORLDVIEW_MODERATOR_MAX_TOKENS", "250")
)
WORLDVIEW_MODERATOR_COUNTERFACTUAL_MAX_TOKENS = int(
    os.getenv("WORLDVIEW_MODERATOR_COUNTERFACTUAL_MAX_TOKENS", "400")
)
LONDON_JUDGE_ENABLED = os.getenv("LONDON_JUDGE_ENABLED", "false").lower() == "true"
LONDON_JUDGE_BASE_URL = os.getenv(
    "LONDON_JUDGE_BASE_URL", "http://host.docker.internal:1234/v1"
)
LONDON_JUDGE_MODEL_NAME = os.getenv("LONDON_JUDGE_MODEL_NAME", "local-model")
LONDON_JUDGE_PREFIX = os.getenv(
    "LONDON_JUDGE_PREFIX", "London, 1870. A student writes: "
)
INFERENCE_ROUTING = {"gpt-4o-mini": "gpt-4-mini", "gpt-4o": "gpt-4o",
                     "meta-llama/Meta-Llama-3.1-405B-Instruct": "llama-405B",
                     "meta-llama/Meta-Llama-3.1-70B-Instruct": "llama-70B", 
                     "meta-llama/Meta-Llama-3.1-8B-Instruct": "llama-8B"}
