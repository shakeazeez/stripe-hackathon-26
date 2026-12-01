"""Deployment configuration, storage adapter, and seed safety tests."""

import tomllib
from pathlib import Path

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.storage import LocalArtifactStorage, SupabaseArtifactStorage
from app.scripts.seed_deployment import _project_ref


def test_vercel_manifest_matches_runtime_requirements() -> None:
    """Keep Vercel's selected pyproject dependencies aligned with requirements."""
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    dependencies = pyproject.get("project", {}).get("dependencies", [])
    requirements = [
        line
        for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    assert set(dependencies) == set(requirements)


def test_local_artifact_storage_round_trip_and_traversal_denial(tmp_path: Path) -> None:
    storage = LocalArtifactStorage(str(tmp_path / "private"))
    storage.ensure_bucket()
    storage.put("worksheets/test.pdf", b"%PDF-safe")
    assert storage.get("worksheets/test.pdf") == b"%PDF-safe"
    with pytest.raises(ValueError):
        storage.put("../outside.pdf", b"no")
    with pytest.raises(ApiError):
        storage.get("missing.pdf")


def test_supabase_storage_uses_private_authenticated_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str, dict[str, str]]] = []

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        calls.append(("POST", url, kwargs["headers"]))  # type: ignore[arg-type]
        return httpx.Response(201)

    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        calls.append(("GET", url, kwargs["headers"]))  # type: ignore[arg-type]
        if "/storage/v1/bucket/" in url:
            return httpx.Response(404)
        return httpx.Response(200, content=b"%PDF-private")

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(httpx, "get", fake_get)
    storage = SupabaseArtifactStorage(
        "https://project-ref.supabase.co", "service-secret", "private-artifacts"
    )
    storage.ensure_bucket()
    storage.put("worksheets/example.pdf", b"%PDF-private")
    assert storage.get("worksheets/example.pdf") == b"%PDF-private"
    assert calls[2][1].endswith("/storage/v1/object/private-artifacts/worksheets/example.pdf")
    assert "/object/authenticated/private-artifacts/" in calls[3][1]
    assert all(call[2]["Authorization"] == "Bearer service-secret" for call in calls)


def test_supabase_configuration_and_project_confirmation_are_strict() -> None:
    with pytest.raises(ValueError, match="Supabase storage"):
        Settings(storage_backend="supabase")
    assert _project_ref("https://abc123.supabase.co") == "abc123"
    with pytest.raises(SystemExit):
        _project_ref("https://example.com")
