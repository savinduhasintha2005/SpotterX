"""FastAPI entry point for the SpotterX backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.config import allowed_origins, validate_production_settings
from backend.database import DatabaseConfigurationError, get_engine
from backend.middleware import SecurityMiddleware
from backend.routers.AttendanceRouter import router as attendance_router
from backend.routers.AuthenticationRouter import router as authentication_router
from backend.routers.CoachRouter import router as coach_router
from backend.routers.DashboardRouter import router as dashboard_router
from backend.routers.FitnessProgressRouter import router as progress_router
from backend.routers.ExercisePackRouter import router as exercise_pack_router
from backend.routers.FitnessProgressRouter import router as fitness_progress_router
from backend.routers.GymRouter import router as gym_router
from backend.routers.MemberRouter import router as member_router
from backend.routers.MembershipRouter import router as membership_router
from backend.routers.NotificationRouter import router as notification_router
from backend.routers.PaymentRouter import router as payment_router
from backend.routers.PlatformRouter import router as platform_router
from backend.routers.UserRouter import router as user_router
from backend.routers.WorkoutTrackingRouter import router as workout_tracking_router
from backend.routers.WorkoutPlanRouter import router as workout_plan_router
from backend.config import allowed_origins,validate_production_settings
from backend.middleware import SecurityMiddleware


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

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "PUT",
        "DELETE",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-XSRF-TOKEN",
        "X-SpotterX-Gym",
    ],
)

app.add_middleware(SecurityMiddleware)

feature_routers = (
    authentication_router,
    attendance_router,
    progress_router,
    gym_router,
    user_router,
    member_router,
    coach_router,
    dashboard_router,
    exercise_pack_router,
    fitness_progress_router,
    notification_router,
    payment_router,
    platform_router,
    membership_router,
    workout_tracking_router,
    workout_plan_router,
)

for feature_router in feature_routers:
    app.include_router(
        feature_router,
        prefix="/api/v1",
    )


@app.exception_handler(DatabaseConfigurationError)
def configuration_error(request, error):
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database is not configured. Check DATABASE_URL."
        },
    )


@app.exception_handler(IntegrityError)
def conflicting_record(request, error):
    return JSONResponse(
        status_code=409,
        content={
            "detail": "This record conflicts with an existing record."
        },
    )


@app.exception_handler(SQLAlchemyError)
def database_error(request, error):
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database operation failed. Please try again."
        },
    )


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    return {
        "status": "ok",
        "message": "Hey Hey API run boi",
    }


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    """Confirm that the API process is running."""
    return {"status": "ok"}


@app.get("/health/db", tags=["Health"])
def database_health() -> dict[str, str]:
    """Check PostgreSQL connectivity with a read-only query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except DatabaseConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured. Check DATABASE_URL.",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed. Check database availability and the server connection settings.",
        ) from None

    return {"status": "ok", "database": "connected"}