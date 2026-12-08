from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.worldview.config_loader import load_npc_profiles, load_prompt_profiles
from app.worldview.paths import resolve_pack_dir


@dataclass(frozen=True)
class NPCProfile:
    npc_id: str
    display_name: str
    pack_id: str
    prompt_profile_key: str
    candidate_count: int
    enabled: bool


class NPCRegistry:
    def __init__(self, *, npcs: list[NPCProfile], default_order: list[str]) -> None:
        if not npcs:
            raise ValueError("NPC registry must contain at least one NPC profile")

        ids = [npc.npc_id for npc in npcs]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate npc_id values found in npc_profiles config")

        prompts = load_prompt_profiles()
        for npc in npcs:
            if not isinstance(prompts.get(npc.prompt_profile_key), dict):
                raise ValueError(
                    f"NPC '{npc.npc_id}' references unknown prompt_profile_key '{npc.prompt_profile_key}'"
                )
            # Fail fast on invalid pack IDs.
            try:
                resolve_pack_dir(npc.pack_id)
            except FileNotFoundError as exc:
                raise ValueError(
                    f"NPC '{npc.npc_id}' references unknown pack_id '{npc.pack_id}'"
                ) from exc

        self._all: dict[str, NPCProfile] = {npc.npc_id: npc for npc in npcs}
        self._enabled_ids = [npc.npc_id for npc in npcs if npc.enabled]
        if not self._enabled_ids:
            raise ValueError("At least one NPC must be enabled")

        self._default_order = self._validate_default_order(default_order)

    def _validate_default_order(self, default_order: list[str]) -> list[str]:
        if not default_order:
            return list(self._enabled_ids)

        unknown = [npc_id for npc_id in default_order if npc_id not in self._all]
        if unknown:
            raise ValueError(f"default_order references unknown NPC IDs: {unknown}")

        disabled = [npc_id for npc_id in default_order if not self._all[npc_id].enabled]
        if disabled:
            raise ValueError(f"default_order includes disabled NPC IDs: {disabled}")

        # Keep order unique and stable.
        seen = set()
        ordered: list[str] = []
        for npc_id in default_order:
            if npc_id not in seen:
                seen.add(npc_id)
                ordered.append(npc_id)

        for npc_id in self._enabled_ids:
            if npc_id not in seen:
                ordered.append(npc_id)
        return ordered

    def get(self, npc_id: str) -> NPCProfile:
        profile = self._all.get(npc_id)
        if profile is None:
            raise KeyError(f"Unknown npc_id '{npc_id}'")
        return profile

    def list_enabled(self) -> list[NPCProfile]:
        return [self._all[npc_id] for npc_id in self._enabled_ids]

    def default_order(self) -> list[str]:
        return list(self._default_order)


def _to_profile(raw: dict) -> NPCProfile:
    candidate_count_raw = raw.get("candidate_count", 1)
    try:
        candidate_count = int(candidate_count_raw)
    except (TypeError, ValueError):
        candidate_count = 1
    candidate_count = max(1, candidate_count)

    return NPCProfile(
        npc_id=str(raw.get("npc_id", "")).strip(),
        display_name=str(raw.get("display_name", "")).strip(),
        pack_id=str(raw.get("pack_id", "")).strip(),
        prompt_profile_key=str(raw.get("prompt_profile_key", "")).strip(),
        candidate_count=candidate_count,
        enabled=bool(raw.get("enabled", True)),
    )


@lru_cache(maxsize=1)
def get_npc_registry() -> NPCRegistry:
    parsed = load_npc_profiles()
    raw_npcs = [item for item in parsed.get("npcs", []) if isinstance(item, dict)]
    npcs = [_to_profile(item) for item in raw_npcs]

    missing = [
        npc.npc_id
        for npc in npcs
        if not npc.npc_id
        or not npc.display_name
        or not npc.pack_id
        or not npc.prompt_profile_key
    ]
    if missing:
        raise ValueError(
            f"NPC profiles contain missing required fields for entries: {missing}"
        )

    default_order = [
        str(item).strip()
        for item in parsed.get("default_order", [])
        if str(item).strip()
    ]
    return NPCRegistry(npcs=npcs, default_order=default_order)
