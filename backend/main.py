from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.llm.qwen_service import qwen_service

configure_logging(settings.log_level)

app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.on_event("startup")
def startup_warm_models() -> None:
    if settings.llm_preload_on_startup:
        qwen_service.preload()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "env": settings.app_env}
