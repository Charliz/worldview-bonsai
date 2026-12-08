import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.bonsai_retrieval import (
    BonsaiRetrievalService,
    build_bonsai_query,
    calculate_corpus_resonance,
    select_relevant_snippets,
)
from app.worldview.config_loader import RetrievalConfig
from app.worldview.types import RetrievedChunk

CONFIG = RetrievalConfig(
    chunk_size_tokens=800,
    chunk_overlap_tokens=120,
    top_k=3,
    bonsai_top_k=6,
    snippet_window_tokens=18,
    max_snippets_per_agent=4,
    min_snippet_overlap_terms=2,
)


class FakeRetrievalStore:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks
        self.calls: list[tuple[str, str, int]] = []

    def retrieve(self, pack_id: str, query: str, k: int) -> list[RetrievedChunk]:
        self.calls.append((pack_id, query, k))
        return self.chunks[:k]


class TestBonsaiRetrieval(unittest.TestCase):
    def test_query_combines_candidate_parent_and_agent_terms(self) -> None:
        query = build_bonsai_query(
            agent_id="cambridge",
            parent_thesis="A society reveals itself through education.",
            candidate_thesis="Curriculum choice reveals national values and historical priorities.",
        )

        self.assertIn("curriculum", query)
        self.assertIn("society", query)
        self.assertIn("evidence", query)
        self.assertIn("sequence", query)

    def test_service_uses_bonsai_top_k(self) -> None:
        store = FakeRetrievalStore([])
        service = BonsaiRetrievalService(retrieval_store=store, config=CONFIG)

        service.retrieve_snippets(
            pack_id="cambridge_1820_1914",
            agent_id="cambridge",
            parent_thesis="Root thesis",
            candidate_thesis="Child thesis",
        )

        self.assertEqual(store.calls[0][2], 6)

    def test_selects_relevant_snippet_from_retrieved_chunk(self) -> None:
        chunks = [
            RetrievedChunk(
                chunk_id="c1",
                pack_id="cambridge_1820_1914",
                source_id="s1",
                text=(
                    "River scenery filled the opening pages. College discipline encouraged "
                    "obedience and preserved social hierarchy among students in daily instruction."
                ),
                score=4.0,
            )
        ]

        snippets = select_relevant_snippets(
            chunks=chunks,
            agent_id="cambridge",
            parent_thesis="A society reveals itself through how it educates citizens.",
            candidate_thesis=(
                "Education systems prioritize obedience over critical thinking to maintain social hierarchy."
            ),
            config=CONFIG,
        )

        self.assertEqual(len(snippets), 1)
        self.assertIn("discipline encouraged obedience", snippets[0].text)
        self.assertIn("hierarchy", snippets[0].text)

        resonance = calculate_corpus_resonance(
            bm25_keywords=[
                "college discipline",
                "social hierarchy",
                "industrial utility",
            ],
            snippets=snippets,
        )
        self.assertEqual(resonance, 0.666667)

    def test_rejects_weak_random_snippet(self) -> None:
        chunks = [
            RetrievedChunk(
                chunk_id="c1",
                pack_id="cambridge_1820_1914",
                source_id="s1",
                text="the path being once broken open, a retreat was by no means to be thought of",
                score=9.0,
            )
        ]

        snippets = select_relevant_snippets(
            chunks=chunks,
            agent_id="cambridge",
            parent_thesis="A society reveals itself through how it educates citizens.",
            candidate_thesis="Curriculum choice reveals national values and historical priorities.",
            config=CONFIG,
        )

        self.assertEqual(snippets, [])
        self.assertEqual(
            calculate_corpus_resonance(
                bm25_keywords=[
                    "curriculum",
                    "national values",
                    "historical priorities",
                ],
                snippets=snippets,
            ),
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
