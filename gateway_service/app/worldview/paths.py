from __future__ import annotations

import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def get_packs_root() -> Path:
    env_root = os.getenv("PACKS_ROOT")
    candidates = []
    if env_root:
        candidates.append(Path(env_root))
    candidates.extend([REPO_ROOT / "packs", Path("/workspace/packs")])

    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return candidate
    raise FileNotFoundError("Could not locate packs directory. Set PACKS_ROOT.")


def resolve_pack_dir(pack_id: str) -> Path:
    packs_root = get_packs_root()
    aliases = {
        "cambridge": "cambridge_1820_1914",
        "heidelberg": "heidelberg_1840_1914",
    }
    normalized = aliases.get(pack_id, pack_id)
    pack_dir = packs_root / normalized
    if not pack_dir.exists():
        raise FileNotFoundError(f"Unknown pack_id '{pack_id}' at {pack_dir}")
    return pack_dir
