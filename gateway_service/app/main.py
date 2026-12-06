from contextlib import asynccontextmanager

from app.api import bonsai, bonsai_experiments, flavor, metrics, worldview
from app.core.security import require_admin_key
from app.middleware.auth_middleware import AuthMiddleware
from app.middleware.logging_middleware import LoggingMiddleware
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    require_admin_key()
    yield


app = FastAPI(lifespan=lifespan)

# Include routers from different modules
app.include_router(metrics.router)
app.include_router(worldview.router)
app.include_router(bonsai.router)
app.include_router(bonsai_experiments.router)
app.include_router(flavor.router)

# Apply middlewares
app.add_middleware(AuthMiddleware)
app.add_middleware(LoggingMiddleware)

# Allow the local Next.js UI to call the gateway during MVP development.
# Keep CORS last so it wraps custom auth/rate-limit middleware and handles
# browser preflight requests before they can be rejected.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
