from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas.bonsai import AgentId
from app.worldview.config_loader import RetrievalConfig, load_retrieval_config
from app.worldview.retrieval.base import RetrievalStore
from app.worldview.text_utils import tokenize
from app.worldview.types import RetrievedChunk


@dataclass(frozen=True)
class RetrievedSnippet:
    snippet_id: str
    chunk_id: str
    pack_id: str
    source_id: str
    text: str
    chunk_score: float
    snippet_score: float
    overlap_terms: tuple[str, ...]
    title: str | None = None
    author: str | None = None
    year: int | None = None
    chapter: str | None = None


_AGENT_QUERY_TERMS: dict[AgentId, tuple[str, ...]] = {
    "cambridge": (
        "evidence",
        "observation",
        "fact",
        "history",
        "discipline",
        "examination",
        "instruction",
        "society",
        "education",
        "precision",
        "sequence",
    ),
    "heidelberg": (
        "system",
        "unity",
        "principle",
        "purpose",
        "history",
        "spirit",
        "freedom",
        "society",
        "student",
        "education",
        "development",
    ),
}

_RULE_QUERY_TERMS: dict[AgentId, dict[str, tuple[str, ...]]] = {
    "cambridge": {
        "Empirical_Verification": (
            "evidence",
            "observed",
            "facts",
            "historical",
            "data",
        ),
        "Logical_Sequencing": (
            "therefore",
            "consequence",
            "premise",
            "follows",
            "cause",
        ),
        "Semantic_Precision": ("exact", "definition", "language", "meaning", "terms"),
    },
    "heidelberg": {
        "Systemic_Unity": ("system", "unity", "whole", "principle", "connection"),
        "Teleological_Purpose": (
            "purpose",
            "development",
            "progress",
            "realization",
            "history",
        ),
        "Anti_Reductionism": ("spirit", "moral", "human", "society", "freedom"),
    },
}

_STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "each",
    "for",
    "from",
    "had",
    "has",
    "have",
    "having",
    "he",
    "her",
    "his",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "must",
    "not",
    "of",
    "on",
    "or",
    "our",
    "over",
    "own",
    "should",
    "so",
    "such",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "will",
    "with",
}


class BonsaiRetrievalService:
    def __init__(
        self,
        *,
        retrieval_store: RetrievalStore,
        config: RetrievalConfig | None = None,
    ) -> None:
        self.retrieval_store = retrieval_store
        self.config = config or load_retrieval_config()

    def retrieve_snippets(
        self,
        *,
        pack_id: str,
        agent_id: AgentId,
        parent_thesis: str,
        candidate_thesis: str,
        retrieval_query: str | None = None,
    ) -> list[RetrievedSnippet]:
        query = build_bonsai_query(
            agent_id=agent_id,
            parent_thesis=parent_thesis,
            candidate_thesis=candidate_thesis,
            retrieval_query=retrieval_query,
        )
        chunks = self.retrieval_store.retrieve(
            pack_id, query, k=self.config.bonsai_top_k
        )
        return select_relevant_snippets(
            chunks=chunks,
            agent_id=agent_id,
            parent_thesis=parent_thesis,
            candidate_thesis=candidate_thesis,
            config=self.config,
        )


def build_bonsai_query(
    *,
    agent_id: AgentId,
    parent_thesis: str,
    candidate_thesis: str,
    retrieval_query: str | None = None,
) -> str:
    query_source = retrieval_query.strip() if retrieval_query else candidate_thesis
    thesis_terms = _ordered_terms(f"{query_source} {parent_thesis}", limit=18)
    agent_terms = list(_AGENT_QUERY_TERMS[agent_id])
    rule_terms = [
        term for terms in _RULE_QUERY_TERMS[agent_id].values() for term in terms
    ]
    return " ".join(_dedupe([*thesis_terms, *agent_terms, *rule_terms]))


def select_relevant_snippets(
    *,
    chunks: list[RetrievedChunk],
    agent_id: AgentId,
    parent_thesis: str,
    candidate_thesis: str,
    config: RetrievalConfig,
) -> list[RetrievedSnippet]:
    thesis_terms = meaningful_terms(candidate_thesis)
    parent_terms = meaningful_terms(parent_thesis)
    rule_terms = {
        _stem_lightly(term)
        for terms in _RULE_QUERY_TERMS[agent_id].values()
        for term in terms
    }
    query_terms = thesis_terms | parent_terms | rule_terms

    candidates: list[RetrievedSnippet] = []
    for chunk in chunks:
        for index, text in enumerate(
            _snippet_windows(chunk.text, config.snippet_window_tokens)
        ):
            snippet_terms = meaningful_terms(text)
            thesis_overlap = thesis_terms & snippet_terms
            rule_overlap = rule_terms & snippet_terms
            query_overlap = query_terms & snippet_terms

            if len(thesis_overlap) < config.min_snippet_overlap_terms:
                continue

            density = len(query_overlap) / max(1, len(snippet_terms))
            score = (
                len(thesis_overlap) * 4.0
                + len(rule_overlap) * 1.5
                + density
                + min(chunk.score, 10.0) / 10.0
            )
            candidates.append(
                RetrievedSnippet(
                    snippet_id=f"{chunk.chunk_id}#s{index + 1}",
                    chunk_id=chunk.chunk_id,
                    pack_id=chunk.pack_id,
                    source_id=chunk.source_id,
                    text=text,
                    chunk_score=chunk.score,
                    snippet_score=round(score, 6),
                    overlap_terms=tuple(sorted(thesis_overlap)),
                    title=chunk.title,
                    author=chunk.author,
                    year=chunk.year,
                    chapter=chunk.chapter,
                )
            )

    candidates.sort(
        key=lambda item: (
            -item.snippet_score,
            -len(item.overlap_terms),
            item.source_id,
            item.chunk_id,
            item.snippet_id,
        )
    )
    return _dedupe_ranked_snippets(candidates, limit=config.max_snippets_per_agent)


def meaningful_terms(value: str) -> set[str]:
    terms: set[str] = set()
    for raw in re.findall(r"[a-z0-9']+", value.lower()):
        term = _stem_lightly(raw)
        if len(term) >= 4 and term not in _STOPWORDS:
            terms.add(term)
    return terms


def normalize_for_contains(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", value.lower()))


def calculate_corpus_resonance(
    *,
    bm25_keywords: list[str],
    snippets: list[RetrievedSnippet],
) -> float:
    """Return historical keyword coverage in the selected retrieval context."""

    keyword_terms = {
        term for keyword in bm25_keywords for term in meaningful_terms(keyword)
    }
    if not keyword_terms or not snippets:
        return 0.0

    snippet_terms = {
        term for snippet in snippets for term in meaningful_terms(snippet.text)
    }
    return round(len(keyword_terms & snippet_terms) / len(keyword_terms), 6)


def _dedupe_ranked_snippets(
    candidates: list[RetrievedSnippet],
    *,
    limit: int,
) -> list[RetrievedSnippet]:
    selected: list[RetrievedSnippet] = []
    selected_terms: list[set[str]] = []
    for candidate in candidates:
        candidate_terms = meaningful_terms(candidate.text)
        candidate_normalized = normalize_for_contains(candidate.text)
        duplicate = False
        for existing, terms in zip(selected, selected_terms):
            existing_normalized = normalize_for_contains(existing.text)
            if (
                candidate_normalized in existing_normalized
                or existing_normalized in candidate_normalized
            ):
                duplicate = True
                break
            overlap = len(candidate_terms & terms)
            union = len(candidate_terms | terms)
            if union and overlap / union >= 0.75:
                duplicate = True
                break
        if duplicate:
            continue
        selected.append(candidate)
        selected_terms.append(candidate_terms)
        if len(selected) >= limit:
            break
    return selected


def _ordered_terms(value: str, *, limit: int) -> list[str]:
    terms: list[str] = []
    for raw in tokenize(value):
        term = _stem_lightly(raw)
        if len(term) >= 4 and term not in _STOPWORDS:
            terms.append(term)
    return _dedupe(terms)[:limit]


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def _snippet_windows(text: str, window_tokens: int) -> list[str]:
    tokens = text.split()
    if not tokens:
        return []
    if len(tokens) <= window_tokens:
        return [_clean_snippet(text)]

    scored_starts = _candidate_starts(tokens=tokens, window_tokens=window_tokens)
    return [
        _clean_snippet(" ".join(tokens[start : start + window_tokens]))
        for start in scored_starts
    ]


def _candidate_starts(*, tokens: list[str], window_tokens: int) -> list[int]:
    step = max(1, window_tokens // 2)
    starts = list(range(0, max(1, len(tokens) - window_tokens + 1), step))
    final_start = max(0, len(tokens) - window_tokens)
    if final_start not in starts:
        starts.append(final_start)
    return starts


def _clean_snippet(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _stem_lightly(term: str) -> str:
    if len(term) > 5 and term.endswith("ies"):
        return f"{term[:-3]}y"
    if len(term) > 5 and term.endswith("ing"):
        return term[:-3]
    if len(term) > 4 and term.endswith("ed"):
        return term[:-2]
    if len(term) > 4 and term.endswith("s"):
        return term[:-1]
    return term
