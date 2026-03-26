from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.worldview.paths import get_packs_root, resolve_pack_dir


@dataclass(frozen=True)
class ArtifactRecord:
    id: str
    pack_id: str
    title: str
    teaser: str
    snippet: str
    source_id: str
    source_path: str
    tags: list[str]


PACK_ALIASES = {
    "cambridge": "cambridge_1820_1914",
    "heidelberg": "heidelberg_1840_1914",
}

REQUIRED_FIELDS = {
    "id": str,
    "title": str,
    "teaser": str,
    "snippet": str,
    "source_id": str,
    "source_path": str,
    "tags": list,
}


class ArtifactValidationError(ValueError):
    pass


def _normalize_pack_id(pack_id: str) -> str:
    return PACK_ALIASES.get(pack_id, pack_id)


def _iter_artifact_files(pack_id: str) -> list[Path]:
    pack_dir = resolve_pack_dir(pack_id)
    artifacts_dir = pack_dir / "artifacts"
    if not artifacts_dir.exists():
        return []
    return sorted(artifacts_dir.glob("*.yaml"))


def _validate_artifact_payload(payload: dict, artifact_file: Path, pack_id: str) -> ArtifactRecord:
    missing = [field for field in REQUIRED_FIELDS if field not in payload]
    if missing:
        raise ArtifactValidationError(
            f"Malformed artifact YAML at {artifact_file}: missing fields {missing}"
        )

    for field, expected_type in REQUIRED_FIELDS.items():
        value = payload[field]
        if not isinstance(value, expected_type):
            raise ArtifactValidationError(
                f"Malformed artifact YAML at {artifact_file}: field '{field}' must be {expected_type.__name__}"
            )

    tags = payload["tags"]
    if any(not isinstance(tag, str) or not tag.strip() for tag in tags):
        raise ArtifactValidationError(
            f"Malformed artifact YAML at {artifact_file}: 'tags' must be a list of non-empty strings"
        )

    for text_field in ["id", "title", "teaser", "snippet", "source_id", "source_path"]:
        if not payload[text_field].strip():
            raise ArtifactValidationError(
                f"Malformed artifact YAML at {artifact_file}: field '{text_field}' cannot be empty"
            )

    return ArtifactRecord(
        id=payload["id"],
        pack_id=pack_id,
        title=payload["title"],
        teaser=payload["teaser"],
        snippet=payload["snippet"],
        source_id=payload["source_id"],
        source_path=payload["source_path"],
        tags=list(tags),
    )


def load_artifacts_for_pack(pack_id: str) -> list[ArtifactRecord]:
    normalized_pack_id = _normalize_pack_id(pack_id)
    artifacts: list[ArtifactRecord] = []

    for artifact_file in _iter_artifact_files(normalized_pack_id):
        try:
            payload = yaml.safe_load(artifact_file.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ArtifactValidationError(
                f"Malformed artifact YAML at {artifact_file}: {exc}"
            ) from exc

        if not isinstance(payload, dict):
            raise ArtifactValidationError(
                f"Malformed artifact YAML at {artifact_file}: expected a YAML mapping/object"
            )

        artifacts.append(
            _validate_artifact_payload(
                payload=payload,
                artifact_file=artifact_file,
                pack_id=normalized_pack_id,
            )
        )

    return sorted(artifacts, key=lambda artifact: artifact.id)


def load_artifacts_for_session_pack(session_pack_id: str) -> list[ArtifactRecord]:
    if session_pack_id == "both":
        return sorted(
            [
                *load_artifacts_for_pack("cambridge_1820_1914"),
                *load_artifacts_for_pack("heidelberg_1840_1914"),
            ],
            key=lambda artifact: (artifact.pack_id, artifact.id),
        )
    return load_artifacts_for_pack(session_pack_id)


def get_artifact_for_session_pack(session_pack_id: str, artifact_id: str) -> ArtifactRecord | None:
    for artifact in load_artifacts_for_session_pack(session_pack_id):
        if artifact.id == artifact_id:
            return artifact
    return None


def list_supported_packs() -> list[dict[str, str | None]]:
    packs_root = get_packs_root()
    return [
        {"id": "cambridge", "pack_dir": str((packs_root / "cambridge_1820_1914").name)},
        {"id": "heidelberg", "pack_dir": str((packs_root / "heidelberg_1840_1914").name)},
        {"id": "both", "pack_dir": None},
    ]
