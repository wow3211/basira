from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (ensures all models are registered on Base.metadata)
from app.api.routes import auth, data_sources, users
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # For local/dev use only - real deployments manage schema changes with
    # Alembic migrations (see backend/alembic/), not create_all().
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Basira API",
    description="Explainable AI platform for beginner-friendly stock/ETF analysis.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(data_sources.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
