# QMetrix

Multi-tenant engineering delivery dashboard that brings Jira, GitHub, GitLab and Azure Boards data into one workspace: daily standup metrics (burndown, burnup, churn, sprint goal), capacity planning, pull-request tracking and release views.

## Structure

- `frontend/` — React 19 + Vite + Tailwind CSS, Auth0 login
- `backend/` — FastAPI (Python), MongoDB via Motor (async), one database per company workspace

## Run locally

Backend:
```bash
cd backend
pip install -r requirements.txt
# set MONGO_URL in backend/.env
uvicorn main:app --reload --port 8000
```

Frontend:
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

## Integrations

Connect Jira, GitHub, GitLab or Azure Boards from the Integrations page; the backend syncs projects, boards, sprints, issues, releases and pull requests into the workspace database, and the standup dashboard reads from there.
