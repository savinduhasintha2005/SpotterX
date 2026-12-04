"""Environment-only settings. Secrets are never returned by the API."""

import os
from backend.database import DatabaseConfigurationError
from dotenv import load_dotenv

load_dotenv()


CLOUDINARY_KEYS = (
    "CLOUDINARY_CLOUD_NAME",
    "CLOUDINARY_API_KEY",
    "CLOUDINARY_API_SECRET",
)
R2_KEYS = (
    "R2_ACCOUNT_ID",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_BUCKET_NAME",
)


def storage_configuration_keys(driver):
    if driver == "cloudinary":
        return CLOUDINARY_KEYS
    if driver == "r2":
        return R2_KEYS
    return ()


def production():
    return os.getenv("APP_ENV", "development") == "production"


def allowed_origins():
    default_origins = (
        "http://localhost:4200,"
        "http://127.0.0.1:4200,"
        "http://localhost:4300,"
        "http://127.0.0.1:4300,"
        "http://localhost:8000,"
        "http://127.0.0.1:8000,"
        "http://127.0.0.1:8001"
    )

    value = os.getenv("CORS_ORIGINS", default_origins)

    return [
        item.strip().rstrip("/")
        for item in value.split(",")
        if item.strip()
    ]


def session_cookie_name():
    return (
        "__Host-spotterx_session"
        if production()
        else (
            "spotterx_testing_session"
            if os.getenv("APP_ENV") == "testing"
            else "spotterx_session"
        )
    )


def validate_production_settings():
    if not production():
        return
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 48 or "replace" in secret.lower():
        raise DatabaseConfigurationError(
            "Production requires a permanent random JWT_SECRET of at least 48 characters."
        )
    driver = os.getenv("STORAGE_DRIVER", "cloudinary")
    if driver not in ("cloudinary", "r2"):
        raise DatabaseConfigurationError(
            "Production receipt storage requires Cloudinary authenticated images or private R2."
        )
    if not all(
        os.getenv(key, "").strip() for key in storage_configuration_keys(driver)
    ):
        raise DatabaseConfigurationError(
            "Production requires credentials for the selected private image storage provider."
        )
    if any(not origin.startswith("https://") for origin in allowed_origins()):
        raise DatabaseConfigurationError("Production browser origins must use HTTPS.")


def csrf_cookie_name():
    return "SPOTTERX-TEST-XSRF" if os.getenv("APP_ENV") == "testing" else "XSRF-TOKEN"
