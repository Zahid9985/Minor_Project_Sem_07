from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    audit,
    auth,
    blueprints,
    courses,
    papers,
    questions,
    templates,
    validation,
)
from app.core.config import get_settings
from app.db import session as db_session
from app.db.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db_session.initialize_database()
    async with db_session.AsyncSessionLocal() as session:
        await seed_demo_data(session)
    yield
    await db_session.engine.dispose()


settings = get_settings()
app = FastAPI(
    title="SynapseExam AI — University Question Paper System",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "synapse-exam-ai"}


app.include_router(auth.router)
app.include_router(courses.router)
app.include_router(questions.router)
app.include_router(validation.router)
app.include_router(blueprints.router)
app.include_router(papers.router)
app.include_router(templates.router)
app.include_router(audit.router)
