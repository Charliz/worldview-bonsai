from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.worldview.npc_registry import get_npc_registry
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
    artifacts: list[ArtifactRecord] = []

    for artifact_file in _iter_artifact_files(pack_id):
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
                pack_id=pack_id,
            )
        )

    return sorted(artifacts, key=lambda artifact: artifact.id)


def _pack_ids_for_npcs(npc_ids: list[str]) -> list[str]:
    registry = get_npc_registry()
    pack_ids: list[str] = []
    seen: set[str] = set()
    for npc_id in npc_ids:
        profile = registry.get(npc_id)
        if profile.pack_id not in seen:
            seen.add(profile.pack_id)
            pack_ids.append(profile.pack_id)
    return pack_ids


def load_artifacts_for_npcs(npc_ids: list[str]) -> list[ArtifactRecord]:
    artifacts: list[ArtifactRecord] = []
    for pack_id in _pack_ids_for_npcs(npc_ids):
        artifacts.extend(load_artifacts_for_pack(pack_id))
    return sorted(artifacts, key=lambda artifact: (artifact.pack_id, artifact.id))


def get_artifact_for_npcs(npc_ids: list[str], artifact_id: str) -> ArtifactRecord | None:
    for artifact in load_artifacts_for_npcs(npc_ids):
        if artifact.id == artifact_id:
            return artifact
    return None


def list_supported_packs() -> list[dict[str, str | None]]:
    registry = get_npc_registry()
    packs_root = get_packs_root()
    seen: set[str] = set()
    rows: list[dict[str, str | None]] = []
    for profile in registry.list_enabled():
        if profile.pack_id in seen:
            continue
        seen.add(profile.pack_id)
        rows.append(
            {
                "id": profile.pack_id,
                "pack_dir": str((packs_root / profile.pack_id).name),
            }
        )
    return rows
