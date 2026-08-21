from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ENVIRONMENT != "development" and settings.JWT_SECRET_KEY == "change-me-in-env":
        raise RuntimeError("JWT_SECRET_KEY must be set to a real secret outside development")
    yield


app = FastAPI(
    title="Portable Personal Agent API",
    version="0.1.0",
    description="Backend for the Portable Personal Agent — Phase 1 foundation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/")
def root() -> dict:
    return {"name": "Portable Personal Agent API", "status": "ok", "docs": "/docs"}
