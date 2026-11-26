"""Private receipt storage. Local storage is restricted to development/tests."""

import hashlib
import io
import os
from pathlib import Path
import warnings
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from cloudinary.exceptions import Error as CloudinaryError
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from Backend.config import production, storage_configuration_keys
from Backend.services import CloudinaryStorageService as cloudinary_storage

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 16_000_000


def storage_driver():
    driver = os.getenv("STORAGE_DRIVER", "cloudinary")
    validate_driver(driver)
    return driver


def validate_driver(driver):
    if driver not in ("cloudinary", "r2", "local") or (
        production() and driver == "local"
    ):
        raise HTTPException(503, "Private receipt storage is not configured correctly.")


def storage_ready(driver=None):
    driver = driver or storage_driver()
    validate_driver(driver)
    if driver == "local":
        return True
    return all(os.getenv(key, "").strip() for key in storage_configuration_keys(driver))


def r2_client():
    # Existing R2 proof records remain readable after the default changes.
    if not storage_ready("r2"):
        raise HTTPException(
            503,
            "Receipt storage is not configured. Ask the platform administrator to configure Cloudflare R2.",
        )
    account_id = os.environ["R2_ACCOUNT_ID"].strip()
    if not account_id.isalnum():
        raise HTTPException(503, "Cloudflare R2 account settings are invalid.")
    return boto3.client(
        "s3",
        endpoint_url="https://" + account_id + ".r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=15,
            retries={"max_attempts": 2},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def normalize_receipt(contents):
    if not contents or len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Upload a receipt image smaller than 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(
                io.BytesIO(contents), formats=["JPEG", "PNG", "WEBP"]
            ) as source:
                if source.width < 80 or source.height < 80:
                    raise ValueError("Image is too small to review.")
                source.load()
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((2400, 2400))
                output = io.BytesIO()
                image.save(output, format="JPEG", quality=90, optimize=True)
                clean = output.getvalue()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise HTTPException(
            422, "Use a valid JPEG, PNG or WebP receipt image, at least 80 × 80 pixels."
        ) from None
    return clean, hashlib.sha256(clean).hexdigest()


def local_path(key):
    base = Path(os.getenv("LOCAL_STORAGE_PATH", ".local/private-receipts")).resolve()
    target = (base / key).resolve()
    if not target.is_relative_to(base):
        raise HTTPException(400, "Invalid storage key.")
    return target


def put_receipt(key, contents, driver=None):
    driver = driver or storage_driver()
    validate_driver(driver)
    if driver == "cloudinary":
        cloudinary_storage.put_receipt(key, contents)
        return
    if driver == "local":
        path = local_path(key)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_bytes(contents)
        path.chmod(0o600)
        return
    try:
        r2_client().put_object(
            Bucket=os.environ["R2_BUCKET_NAME"],
            Key=key,
            Body=contents,
            ContentType="image/jpeg",
            CacheControl="private, no-store",
        )
    except (BotoCoreError, ClientError):
        raise HTTPException(
            503, "Cloudflare receipt storage is temporarily unavailable. Please retry."
        ) from None


def read_receipt(key, driver):
    validate_driver(driver)
    if driver == "cloudinary":
        return cloudinary_storage.read_receipt(key)
    if driver == "local":
        try:
            return local_path(key).read_bytes()
        except FileNotFoundError:
            raise HTTPException(404, "Receipt image not found.") from None
    try:
        result = r2_client().get_object(Bucket=os.environ["R2_BUCKET_NAME"], Key=key)
        with result["Body"] as body:
            return body.read(MAX_UPLOAD_BYTES + 1)
    except (BotoCoreError, ClientError):
        raise HTTPException(503, "Receipt image is temporarily unavailable.") from None


def remove_receipt(key, driver):
    try:
        validate_driver(driver)
        if driver == "cloudinary":
            cloudinary_storage.remove_receipt(key)
        elif driver == "local":
            local_path(key).unlink(missing_ok=True)
        elif driver == "r2":
            r2_client().delete_object(Bucket=os.environ["R2_BUCKET_NAME"], Key=key)
    except (
        BotoCoreError,
        ClientError,
        CloudinaryError,
        HTTPException,
        OSError,
        ValueError,
    ):
        # Compare the generated receipt prefix with database object_key references
        # before manually removing an orphan left by a failed database transaction.
        import logging

        logging.getLogger(__name__).error(
            "Receipt cleanup failed; review unreferenced objects in private storage."
        )


def check_connection():
    driver = storage_driver()
    if driver == "cloudinary":
        return cloudinary_storage.check_connection()
    if driver == "local":
        return {
            "connected": True,
            "driver": "local",
            "message": "Isolated local test storage is available.",
        }
    try:
        r2_client().head_bucket(Bucket=os.environ["R2_BUCKET_NAME"])
    except (BotoCoreError, ClientError):
        raise HTTPException(
            503,
            "Cloudflare R2 could not be reached. Check the private bucket and server credentials.",
        ) from None
    return {
        "connected": True,
        "driver": "r2",
        "message": "The private Cloudflare R2 bucket is reachable.",
    }
