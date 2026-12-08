from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional

from app.core.config import (
    LONDON_JUDGE_BASE_URL,
    LONDON_JUDGE_ENABLED,
    LONDON_JUDGE_MODEL_NAME,
    LONDON_JUDGE_PREFIX,
)
from app.worldview.paths import get_packs_root
from app.worldview.text_utils import tokenize
from app.worldview.types import StyleDriftResult

MODERN_STYLE_MARKERS = {
    "okay",
    "ok",
    "gonna",
    "wanna",
    "awesome",
    "cool",
    "stuff",
    "basically",
    "totally",
    "literally",
}

PERIOD_STYLE_MARKERS = {
    "thou",
    "thee",
    "thy",
    "whilst",
    "shall",
    "hath",
    "wherefore",
    "thereof",
    "herein",
    "therein",
}


@lru_cache(maxsize=1)
def load_taboo_terms() -> tuple[str, ...]:
    terms_path = get_packs_root() / "_shared" / "taboo_terms.txt"
    if not terms_path.exists():
        return tuple()

    terms = []
    for raw_line in terms_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip().lower()
        if line and not line.startswith("#"):
            terms.append(line)
    return tuple(terms)


def detect_modern_leaks(text: str) -> list[str]:
    lower = text.lower()
    matches = [term for term in load_taboo_terms() if term in lower]
    return sorted(set(matches))


def heuristic_style_drift_score(
    text: str, modern_leak_flags: list[str] | None = None
) -> int:
    modern_leak_flags = modern_leak_flags or detect_modern_leaks(text)
    tokens = tokenize(text)

    score = 10

    # Strong penalty for direct taboo leaks.
    score += min(len(modern_leak_flags) * 20, 60)

    # Lighter penalties for modern colloquial style.
    modern_marker_count = sum(1 for token in tokens if token in MODERN_STYLE_MARKERS)
    score += min(modern_marker_count * 5, 25)

    # Mild reward for period-like diction.
    period_marker_count = sum(1 for token in tokens if token in PERIOD_STYLE_MARKERS)
    score -= min(period_marker_count * 3, 20)

    # Extra punctuation/noise penalty often seen in informal modern chat.
    score += min(len(re.findall(r"[!]{2,}|[?]{2,}", text)) * 4, 12)

    return max(0, min(100, score))


def _call_london_judge(text: str) -> Optional[float]:
    if not LONDON_JUDGE_ENABLED:
        return None

    try:
        import httpx

        with httpx.Client(timeout=8.0) as client:
            response = client.post(
                f"{LONDON_JUDGE_BASE_URL}/chat/completions",
                json={
                    "model": LONDON_JUDGE_MODEL_NAME,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Return ONLY one number from 0 to 100 for style drift.",
                        },
                        {"role": "user", "content": f"{LONDON_JUDGE_PREFIX}{text}"},
                    ],
                    "temperature": 0,
                },
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            match = re.search(r"\d+(?:\.\d+)?", content)
            if not match:
                return None
            return max(0.0, min(100.0, float(match.group(0))))
    except Exception:
        return None


def compute_style_drift(text: str) -> StyleDriftResult:
    modern_leak_flags = detect_modern_leaks(text)
    heuristic_score = heuristic_style_drift_score(text, modern_leak_flags)
    london_judge_score = _call_london_judge(text)
    return StyleDriftResult(
        modern_leak_flags=modern_leak_flags,
        heuristic_score=heuristic_score,
        london_judge_score=london_judge_score,
    )
