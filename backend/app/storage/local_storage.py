from pathlib import Path
from typing import Union

from app.core.config import get_settings

settings = get_settings()
UPLOAD_DIR = Path(settings.UPLOAD_DIR)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _resolve_path(key: str) -> Path:
	safe_key = Path(key)
	return UPLOAD_DIR / safe_key


def upload_file(key: str, data: Union[bytes, bytearray], content_type: str | None = None) -> str:
	path = _resolve_path(key)
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_bytes(bytes(data))
	return str(path)


def download_file(key: str) -> bytes:
	path = _resolve_path(key)
	return path.read_bytes()


def file_exists(key: str) -> bool:
	return _resolve_path(key).exists()
