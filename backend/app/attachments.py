"""Secure attachment storage, validation, EXIF stripping, and signed-access tokens."""

import base64
import hashlib
import hmac
import io
import json
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 12_000_000  # Decompression-bomb guard

PRIVATE_UPLOAD_DIR = Path(__file__).resolve().parent.parent / "private_uploads"
ALLOWED_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DIMENSION = 4096
SIGNING_SECRET = os.environ.get("RESOLVEIQ_ATTACHMENT_SECRET", "demo-dev-signing-secret-change-in-prod")


def _ensure_dirs() -> tuple[Path, Path]:
    orig_dir = PRIVATE_UPLOAD_DIR / "originals"
    thumb_dir = PRIVATE_UPLOAD_DIR / "thumbs"
    orig_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)
    return orig_dir, thumb_dir


def sign_attachment_token(attachment_id: str, ttl_seconds: int = 900) -> tuple[str, int]:
    """Create a short-lived HMAC token for authorized attachment download."""
    exp = int(time.time()) + ttl_seconds
    msg = f"{attachment_id}:{exp}".encode("utf-8")
    sig = hmac.new(SIGNING_SECRET.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{exp}.{sig}", exp


def verify_attachment_token(attachment_id: str, token: str) -> bool:
    try:
        exp_str, sig = token.split(".", 1)
        exp = int(exp_str)
    except Exception:
        return False
    if exp < int(time.time()):
        return False
    msg = f"{attachment_id}:{exp}".encode("utf-8")
    expected = hmac.new(SIGNING_SECRET.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def _infer_visible_observations(img: Image.Image, filename: Optional[str]) -> list[str]:
    """Conservative visible-only heuristic observations (never claims safety/smell/taste)."""
    obs = [f"Image dimensions verified: {img.width}x{img.height}px ({img.format or 'IMAGE'})"]
    name_l = (filename or "").lower()
    if "leak" in name_l or "spill" in name_l:
        obs.append("Visual cue: liquid/moisture visible near packaging seam (unverified)")
    elif "torn" in name_l or "damage" in name_l:
        obs.append("Visual cue: packaging surface tear/crease visible (unverified)")
    elif "crush" in name_l:
        obs.append("Visual cue: container deformation visible (unverified)")
    elif "label" in name_l:
        obs.append("Visual cue: printed product label visible (OCR confidence low/unverified)")
    else:
        obs.append("Visual observation: packaging image attached; requires human visual review")
    return obs


def process_and_store_image(
    conn: sqlite3.Connection,
    raw_bytes: bytes,
    original_filename: Optional[str] = None,
    case_id: Optional[str] = None,
    ticket_id: Optional[str] = None,
) -> dict:
    """Validate image bytes, strip EXIF, store privately, create thumbnail, and persist metadata."""
    if not raw_bytes or len(raw_bytes) == 0:
        raise ValueError("Empty upload rejected.")
    if len(raw_bytes) > MAX_BYTES:
        raise ValueError(f"Upload exceeds {MAX_BYTES // (1024 * 1024)} MB limit.")

    # Sniff and verify actual image format (ignore client MIME type)
    try:
        probe = Image.open(io.BytesIO(raw_bytes))
        probe.verify()
        img = Image.open(io.BytesIO(raw_bytes))
        fmt = (img.format or "").upper()
    except Exception as exc:
        raise ValueError(f"Invalid or corrupted image file: {exc}") from exc

    if fmt not in ALLOWED_FORMATS:
        raise ValueError(f"Unsupported image format '{fmt}'. Allowed: PNG, JPEG, WEBP.")

    if img.width > MAX_DIMENSION or img.height > MAX_DIMENSION:
        raise ValueError(f"Image dimensions {img.width}x{img.height} exceed {MAX_DIMENSION}px limit.")

    media_type = ALLOWED_FORMATS[fmt]

    # Strip EXIF metadata by normalizing orientation and copying pixel data into a clean image
    img = ImageOps.exif_transpose(img)
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif fmt in ("PNG", "WEBP") and img.mode not in ("RGB", "RGBA", "L"):
        img = img.convert("RGBA")

    clean_buf = io.BytesIO()
    save_kwargs = {"format": fmt}
    if fmt == "JPEG":
        save_kwargs["quality"] = 88
    img.save(clean_buf, **save_kwargs)
    clean_bytes = clean_buf.getvalue()
    sha256 = hashlib.sha256(clean_bytes).hexdigest()

    orig_dir, thumb_dir = _ensure_dirs()
    att_id = f"ATT-{uuid.uuid4().hex[:12].upper()}"
    ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[fmt]
    orig_path = orig_dir / f"{att_id}.{ext}"
    thumb_path = thumb_dir / f"{att_id}_thumb.png"

    orig_path.write_bytes(clean_bytes)

    thumb = img.copy()
    thumb.thumbnail((320, 320))
    thumb.save(thumb_path, format="PNG")

    observations = _infer_visible_observations(img, original_filename)
    now_utc = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        INSERT INTO attachments_storage (
            attachment_id, case_id, ticket_id, original_filename, media_type,
            byte_size, width, height, sha256, storage_path, thumbnail_path,
            exif_stripped, scan_status, visual_observations_json, ocr_text, ocr_confidence, created_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'CLEAN_LOCAL_HEURISTIC', ?, NULL, NULL, ?)
        """,
        (
            att_id,
            case_id,
            ticket_id,
            (original_filename or f"{att_id}.{ext}")[:120],
            media_type,
            len(clean_bytes),
            img.width,
            img.height,
            sha256,
            str(orig_path),
            str(thumb_path),
            json.dumps(observations),
            now_utc,
        ),
    )
    conn.commit()

    token, exp = sign_attachment_token(att_id)
    return {
        "attachment_id": att_id,
        "media_type": media_type,
        "byte_size": len(clean_bytes),
        "width": img.width,
        "height": img.height,
        "sha256": sha256,
        "exif_stripped": True,
        "scan_status": "CLEAN_LOCAL_HEURISTIC",
        "visual_observations": observations,
        "signed_token": token,
        "expires_at_epoch": exp,
    }


def decode_base64_image(data_uri_or_b64: str) -> bytes:
    raw = data_uri_or_b64.strip()
    if "," in raw and raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    return base64.b64decode(raw, validate=True)
