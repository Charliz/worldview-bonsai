from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import yaml
from app.worldview.paths import get_packs_root


@dataclass(frozen=True)
class RetrievalConfig:
    chunk_size_tokens: int
    chunk_overlap_tokens: int
    top_k: int
    bonsai_top_k: int
    snippet_window_tokens: int
    max_snippets_per_agent: int
    min_snippet_overlap_terms: int


DEFAULT_RETRIEVAL_CONFIG = RetrievalConfig(
    chunk_size_tokens=800,
    chunk_overlap_tokens=120,
    top_k=3,
    bonsai_top_k=6,
    snippet_window_tokens=80,
    max_snippets_per_agent=4,
    min_snippet_overlap_terms=2,
)


def load_retrieval_config() -> RetrievalConfig:
    config_path = get_packs_root() / "_shared" / "retrieval_config.yaml"
    if not config_path.exists():
        return DEFAULT_RETRIEVAL_CONFIG

    parsed = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}

    return RetrievalConfig(
        chunk_size_tokens=int(
            parsed.get("chunk_size_tokens", DEFAULT_RETRIEVAL_CONFIG.chunk_size_tokens)
        ),
        chunk_overlap_tokens=int(
            parsed.get(
                "chunk_overlap_tokens", DEFAULT_RETRIEVAL_CONFIG.chunk_overlap_tokens
            )
        ),
        top_k=int(parsed.get("top_k", DEFAULT_RETRIEVAL_CONFIG.top_k)),
        bonsai_top_k=int(
            parsed.get("bonsai_top_k", DEFAULT_RETRIEVAL_CONFIG.bonsai_top_k)
        ),
        snippet_window_tokens=int(
            parsed.get(
                "snippet_window_tokens", DEFAULT_RETRIEVAL_CONFIG.snippet_window_tokens
            )
        ),
        max_snippets_per_agent=int(
            parsed.get(
                "max_snippets_per_agent",
                DEFAULT_RETRIEVAL_CONFIG.max_snippets_per_agent,
            )
        ),
        min_snippet_overlap_terms=int(
            parsed.get(
                "min_snippet_overlap_terms",
                DEFAULT_RETRIEVAL_CONFIG.min_snippet_overlap_terms,
            )
        ),
    )


DEFAULT_PROMPT_PROFILES: dict = {
    "shared_response_rules": "",
    "cambridge": {
        "layer_1_priors": "",
        "layer_2_context": "",
    },
    "heidelberg": {
        "layer_1_priors": "",
        "layer_2_context": "",
    },
    "moderator": {
        "layer_1_role": "",
        "layer_2_attention": "",
        "layer_3_protocol": "",
        "required_fields": "",
        "field_guidance": "",
        "additional_rules": "",
    },
}

DEFAULT_NPC_PROFILES: dict = {
    "npcs": [
        {
            "npc_id": "cambridge",
            "display_name": "Cambridge Student",
            "pack_id": "cambridge_1820_1914",
            "prompt_profile_key": "cambridge",
            "candidate_count": 3,
            "enabled": True,
        },
        {
            "npc_id": "heidelberg",
            "display_name": "Heidelberg Student",
            "pack_id": "heidelberg_1840_1914",
            "prompt_profile_key": "heidelberg",
            "candidate_count": 1,
            "enabled": True,
        },
    ],
    "default_order": ["cambridge", "heidelberg"],
}


@lru_cache(maxsize=1)
def load_prompt_profiles() -> dict:
    config_path = get_packs_root() / "_shared" / "prompt_profiles.yaml"
    if not config_path.exists():
        return DEFAULT_PROMPT_PROFILES

    parsed = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(parsed, dict):
        return DEFAULT_PROMPT_PROFILES

    merged = {
        **DEFAULT_PROMPT_PROFILES,
        **parsed,
    }
    # Ensure expected nested maps exist.
    for key in ["cambridge", "heidelberg", "moderator"]:
        if not isinstance(merged.get(key), dict):
            merged[key] = DEFAULT_PROMPT_PROFILES[key]
    return merged


@lru_cache(maxsize=1)
def load_npc_profiles() -> dict:
    config_path = get_packs_root() / "_shared" / "npc_profiles.yaml"
    if not config_path.exists():
        return DEFAULT_NPC_PROFILES

    parsed = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(parsed, dict):
        return DEFAULT_NPC_PROFILES

    merged = {
        **DEFAULT_NPC_PROFILES,
        **parsed,
    }
    if not isinstance(merged.get("npcs"), list):
        merged["npcs"] = DEFAULT_NPC_PROFILES["npcs"]
    if not isinstance(merged.get("default_order"), list):
        merged["default_order"] = DEFAULT_NPC_PROFILES["default_order"]
    return merged
