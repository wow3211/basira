import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (ensures all models are registered on Base.metadata)
from app.api.routes import advisor, assets, chat, insights, auth, data_sources, market, users, watchlist
from app.config import settings, unsafe_settings
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # For local/dev use only - real deployments manage schema changes with
    # Alembic migrations (see backend/alembic/), not create_all().
    Base.metadata.create_all(bind=engine)
    for problem in unsafe_settings():
        logging.getLogger("basira").warning("UNSAFE CONFIGURATION: %s", problem)
    yield


app = FastAPI(
    title="Basira API",
    description="Explainable AI platform for beginner-friendly stock/ETF analysis.",
    version="0.1.0",
    lifespan=lifespan,
)

# Lets the React dev server (a different origin: localhost:5173 vs the API's
# localhost:8000) call this API from the browser. Without this, every
# request from the frontend fails with a CORS error before it even reaches
# our route handlers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(data_sources.router)
app.include_router(assets.router)
app.include_router(watchlist.router)
app.include_router(market.router)
app.include_router(advisor.router)
app.include_router(insights.router)
app.include_router(chat.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
