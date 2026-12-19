from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import general_router, jira_router, github_router, gitlab_router, azure_boards_router, slack_router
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

