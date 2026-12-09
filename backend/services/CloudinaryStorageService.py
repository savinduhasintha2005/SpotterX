"""Cloudinary Free-compatible image storage with authenticated delivery.

Only the backend signs uploads and delivery URLs. The browser receives image
bytes from the existing owner/admin receipt endpoint, never a Cloudinary URL.
"""

import io
import os
import re
from urllib.parse import urlsplit

import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
from cloudinary.exceptions import Error as CloudinaryError
import httpx
from fastapi import HTTPException

from backend.config import CLOUDINARY_KEYS

MAX_IMAGE_BYTES = 5 * 1024 * 1024


def credentials():
    if not all(os.getenv(key, "").strip() for key in CLOUDINARY_KEYS):
        raise HTTPException(
            503,
            "Receipt storage is not configured. Ask the platform administrator to configure Cloudinary.",
        )
    cloud_name = os.environ["CLOUDINARY_CLOUD_NAME"].strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", cloud_name):
        raise HTTPException(503, "Cloudinary cloud name is invalid.")
    # Per-call options avoid global SDK configuration being shared or mutated.
    return {
        "cloud_name": cloud_name,
        "api_key": os.environ["CLOUDINARY_API_KEY"].strip(),
        "api_secret": os.environ["CLOUDINARY_API_SECRET"].strip(),
        "secure": True,
        "signature_algorithm": "sha256",
        "timeout": 20,
    }


def public_id(key):
    # The application creates these keys; users cannot choose a Cloudinary path.
    if not re.fullmatch(
        r"receipts/gym-[1-9][0-9]*/invoice-[1-9][0-9]*/[a-f0-9]{32}\.jpg", key
    ):
        raise HTTPException(503, "Receipt storage reference is invalid.")
    return "spotterx/" + key.removesuffix(".jpg")


def put_receipt(key, contents):
    options = credentials()
    asset_id = public_id(key)
    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(contents),
            public_id=asset_id,
            resource_type="image",
            type="authenticated",
            format="jpg",
            overwrite=False,
            unique_filename=False,
            use_filename=False,
            headers={"X-Robots-Tag": "noindex, nofollow"},
            **options,
        )
        if (
            not isinstance(result, dict)
            or result.get("public_id") != asset_id
            or result.get("type") != "authenticated"
            or result.get("resource_type") != "image"
            or result.get("format") != "jpg"
        ):
            raise HTTPException(
                503, "Cloudinary did not confirm private image storage."
            )
    except (CloudinaryError, OSError, ValueError):
        # Do not return SDK errors: they can contain account details or URLs.
        raise HTTPException(
            503, "Cloudinary image storage is temporarily unavailable. Please retry."
        ) from None


def read_receipt(key):
    options = credentials()
    try:
        url, _ = cloudinary.utils.cloudinary_url(
            public_id(key),
            resource_type="image",
            type="authenticated",
            format="jpg",
            sign_url=True,
            auth_token=False,
            private_cdn=False,
            secure_distribution="res.cloudinary.com",
            **options,
        )
        target = urlsplit(url)
        if (
            target.scheme != "https"
            or target.netloc != "res.cloudinary.com"
            or not target.path.startswith(
                "/" + options["cloud_name"] + "/image/authenticated/"
            )
        ):
            raise HTTPException(503, "Cloudinary image delivery is misconfigured.")
        # No redirect or signed URL is sent to the browser. Stream with a hard
        # bound so a provider error or oversized reply cannot exhaust memory.
        with httpx.stream(
            "GET", url, timeout=httpx.Timeout(20, connect=5), follow_redirects=False
        ) as response:
            if response.status_code == 404:
                raise HTTPException(404, "Receipt image not found.")
            if (
                response.status_code != 200
                or response.headers.get("content-type", "").split(";")[0]
                != "image/jpeg"
            ):
                raise HTTPException(503, "Receipt image is temporarily unavailable.")
            contents = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                if len(contents) + len(chunk) > MAX_IMAGE_BYTES:
                    raise HTTPException(503, "Receipt image exceeds the storage limit.")
                contents.extend(chunk)
            if not contents:
                raise HTTPException(503, "Receipt image is temporarily unavailable.")
            return bytes(contents)
    except (CloudinaryError, httpx.HTTPError, OSError, ValueError):
        raise HTTPException(503, "Receipt image is temporarily unavailable.") from None


def remove_receipt(key):
    result = cloudinary.uploader.destroy(
        public_id(key),
        resource_type="image",
        type="authenticated",
        invalidate=True,
        **credentials(),
    )
    if not isinstance(result, dict) or result.get("result") not in ("ok", "not found"):
        raise CloudinaryError("Receipt cleanup was not confirmed")


def check_connection():
    try:
        result = cloudinary.api.ping(**credentials())
        if not isinstance(result, dict) or result.get("status") != "ok":
            raise HTTPException(503, "Cloudinary did not confirm the connection.")
    except (CloudinaryError, OSError, ValueError):
        raise HTTPException(
            503, "Cloudinary could not be reached. Check the server credentials."
        ) from None
    return {
        "connected": True,
        "driver": "cloudinary",
        "message": "Cloudinary is reachable. Receipts use authenticated image storage.",
    }
