from fastapi import FastAPI
from contextlib import asynccontextmanager
from Backend.routers.MemberRouter import router as member_router
from Backend.config import allowed_origins, validate_production_settings


@asynccontextmanager
async def lifespan(app):
    validate_production_settings()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="SpotterX API",
    version="2.0.0",
    description="Gym management and fitness tracking",
)

app.include_router(member_router, prefix="/api/v1")