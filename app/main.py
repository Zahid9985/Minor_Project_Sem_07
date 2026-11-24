from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import blueprints, courses, papers, questions, validation
from app.core.config import get_settings
from app.db.session import engine, initialize_pgvector


@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_pgvector(engine)
    yield
    await engine.dispose()


settings = get_settings()
app = FastAPI(
    title="AI-Assisted University Question Paper System",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(courses.router)
app.include_router(questions.router)
app.include_router(validation.router)
app.include_router(blueprints.router)
app.include_router(papers.router)
