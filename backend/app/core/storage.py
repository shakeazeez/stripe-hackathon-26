"""Private artifact storage adapters for local development and Supabase deployment."""

from json import JSONDecodeError
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.core.errors import ApiError


def _safe_key(key: str) -> str:
    """Return a canonical relative object key and reject traversal or empty segments."""
    path = PurePosixPath(key)
    if path.is_absolute() or not path.parts or any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError("Artifact key must be a safe relative path")
    return path.as_posix()


class LocalArtifactStorage:
    """Private-directory adapter used only by local demo and tests."""

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def ensure_bucket(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, content: bytes, content_type: str = "application/pdf") -> None:
        del content_type
        path = (self.root / _safe_key(key)).resolve()
        if self.root not in path.parents:
            raise ValueError("Artifact path escaped its private root")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def get(self, key: str) -> bytes:
        path = (self.root / _safe_key(key)).resolve()
        if self.root not in path.parents or not path.is_file():
            raise ApiError(404, "download_not_found", "Download not found")
        return path.read_bytes()


class SupabaseArtifactStorage:
    """Service-role adapter for one private Supabase Storage bucket."""

    def __init__(self, url: str, service_role_key: str, bucket: str) -> None:
        self.url = url.rstrip("/")
        self.key = service_role_key
        self.bucket = _safe_key(bucket)

    @property
    def _headers(self) -> dict[str, str]:
        headers = {"apikey": self.key}
        if not self.key.startswith("sb_secret_"):
            # Legacy service_role keys are JWTs. New sb_secret keys are opaque
            # API keys and must be sent as apikey, not as a bearer token.
            headers["Authorization"] = f"Bearer {self.key}"
        return headers

    @staticmethod
    def _response_detail(response: httpx.Response) -> str:
        """Return a short provider error without exposing request credentials."""
        detail = response.text.strip().replace("\n", " ")
        return f": {detail[:300]}" if detail else ""

    def ensure_bucket(self) -> None:
        """Idempotently create a private bucket for deployment seeding."""
        bucket = quote(self.bucket, safe="")
        existing = httpx.get(
            f"{self.url}/storage/v1/bucket/{bucket}", headers=self._headers, timeout=20
        )
        if existing.status_code == 200:
            return
        missing_bucket = existing.status_code == 404
        if existing.status_code == 400:
            try:
                error = existing.json()
            except JSONDecodeError:
                error = {}
            missing_bucket = (
                isinstance(error, dict)
                and (str(error.get("statusCode")) == "404" or error.get("code") == "NoSuchBucket")
            )
        if not missing_bucket:
            raise RuntimeError(
                f"Supabase bucket lookup failed with HTTP {existing.status_code}"
                f"{self._response_detail(existing)}"
            )
        response = httpx.post(
            f"{self.url}/storage/v1/bucket",
            headers={**self._headers, "Content-Type": "application/json"},
            json={
                "id": self.bucket,
                "name": self.bucket,
                "public": False,
                "file_size_limit": 10_485_760,
                "allowed_mime_types": ["application/pdf"],
            },
            timeout=20,
        )
        if response.status_code not in {200, 201}:
            raise RuntimeError(
                f"Supabase bucket setup failed with HTTP {response.status_code}"
                f"{self._response_detail(response)}"
            )

    def put(self, key: str, content: bytes, content_type: str = "application/pdf") -> None:
        object_key = quote(_safe_key(key), safe="/")
        bucket = quote(self.bucket, safe="")
        response = httpx.post(
            f"{self.url}/storage/v1/object/{bucket}/{object_key}",
            headers={
                **self._headers,
                "Content-Type": content_type,
                "x-upsert": "true",
            },
            content=content,
            timeout=30,
        )
        if response.status_code not in {200, 201}:
            raise RuntimeError(f"Supabase artifact upload failed with HTTP {response.status_code}")

    def get(self, key: str) -> bytes:
        object_key = quote(_safe_key(key), safe="/")
        bucket = quote(self.bucket, safe="")
        response = httpx.get(
            f"{self.url}/storage/v1/object/authenticated/{bucket}/{object_key}",
            headers=self._headers,
            timeout=30,
        )
        if response.status_code == 404:
            raise ApiError(404, "download_not_found", "Download not found")
        if response.status_code != 200:
            raise ApiError(503, "storage_unavailable", "Private storage is unavailable")
        return response.content


def artifact_storage(settings: Settings) -> LocalArtifactStorage | SupabaseArtifactStorage:
    """Construct the configured private storage adapter without exposing its credentials."""
    if settings.storage_backend == "supabase":
        return SupabaseArtifactStorage(
            settings.supabase_url,
            settings.supabase_service_role_key,
            settings.supabase_storage_bucket,
        )
    return LocalArtifactStorage(settings.artifact_directory)
