"""Evidence file storage: user uploads on disk, demo images bundled with the app."""
import hashlib
import io
from pathlib import Path
from typing import Any

from ..config import Settings

ASSET_DIR = Path(__file__).resolve().parent.parent / 'seed' / 'assets'
ASSET_PREFIX = 'asset:'

IMAGE_TYPES = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp'}
EVIDENCE_TYPES = {**IMAGE_TYPES, 'application/pdf': '.pdf', 'audio/webm': '.webm'}


def save_upload(settings: Settings, evidence_id: str, data: bytes, content_type: str) -> str:
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{evidence_id}{EVIDENCE_TYPES.get(content_type, ".bin")}'
    path.write_bytes(data)
    return str(path)


def resolve(storage_path: str | None) -> Path | None:
    if not storage_path:
        return None
    if storage_path.startswith(ASSET_PREFIX):
        path = ASSET_DIR / storage_path[len(ASSET_PREFIX):]
    else:
        path = Path(storage_path)
    return path if path.is_file() else None


def read(storage_path: str | None) -> bytes | None:
    path = resolve(storage_path)
    return path.read_bytes() if path else None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def image_metadata(data: bytes) -> dict[str, Any]:
    """Best-effort EXIF extraction: capture time and GPS position when the photo carries them."""
    try:
        from PIL import Image
        from PIL.ExifTags import IFD

        with Image.open(io.BytesIO(data)) as img:
            meta: dict[str, Any] = {'width': img.width, 'height': img.height}
            exif = img.getexif()
            taken = exif.get_ifd(IFD.Exif).get(36867) or exif.get(306)
            if taken:
                meta['taken_at'] = str(taken)
            gps = exif.get_ifd(IFD.GPSInfo)
            if gps and 2 in gps and 4 in gps:
                meta['gps'] = {'latitude': _dms(gps[2], gps.get(1)), 'longitude': _dms(gps[4], gps.get(3))}
            return meta
    except Exception:
        return {}


def _dms(value: Any, ref: str | None) -> float:
    deg, minutes, seconds = (float(x) for x in value)
    result = deg + minutes / 60 + seconds / 3600
    return round(-result if ref in ('S', 'W') else result, 6)


def thumbnail_jpeg(data: bytes, max_side: int = 768) -> bytes | None:
    """Downscale an image for vision-model calls."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            img = img.convert('RGB')
            img.thumbnail((max_side, max_side))
            out = io.BytesIO()
            img.save(out, format='JPEG', quality=82)
            return out.getvalue()
    except Exception:
        return None
