from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import phase2,  general_router, jira_router, github_router, gitlab_router, azure_boards_router, slack_router
from core.config import ALLOWED_ORIGINS

app = FastAPI(title="Prismara Backend API")

allowed_origins = [origin.strip() for origin in ALLOWED_ORIGINS.split(",") if origin.strip()] if ALLOWED_ORIGINS else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(general_router)
app.include_router(jira_router)
app.include_router(github_router)
app.include_router(gitlab_router)
app.include_router(azure_boards_router)
app.include_router(slack_router)
app.include_router(phase2.router)

import asyncio as _asyncio
@app.on_event("startup")
async def _start_scheduler():
    try:
        from services.phase2_service import scheduler_loop
        app.state.scheduler_task=_asyncio.create_task(scheduler_loop())
    except Exception:
        pass
