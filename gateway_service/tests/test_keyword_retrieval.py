import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.retrieval.keyword_store import KeywordRetrievalStore


class TestKeywordRetrieval(unittest.TestCase):
    def test_keyword_retrieval_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            pack_id = "test_pack"
            pack_dir = tmp_path / pack_id / "index"
            pack_dir.mkdir(parents=True)

            chunks = [
                {
                    "chunk_id": "c1",
                    "pack_id": pack_id,
                    "source_id": "s1",
                    "title": "t",
                    "author": "a",
                    "year": 1900,
                    "chapter": None,
                    "text": "college discipline and tutor authority",
                },
                {
                    "chunk_id": "c2",
                    "pack_id": pack_id,
                    "source_id": "s2",
                    "title": "t",
                    "author": "a",
                    "year": 1900,
                    "chapter": None,
                    "text": "river scenery and architecture",
                },
                {
                    "chunk_id": "c3",
                    "pack_id": pack_id,
                    "source_id": "s3",
                    "title": "t",
                    "author": "a",
                    "year": 1900,
                    "chapter": None,
                    "text": "discipline examinations discipline",
                },
            ]
            (pack_dir / "chunks.json").write_text(json.dumps(chunks), encoding="utf-8")

            os.environ["PACKS_ROOT"] = str(tmp_path)
            store = KeywordRetrievalStore()
            results = store.retrieve(pack_id, "discipline", k=2)

            self.assertEqual([item.chunk_id for item in results], ["c3", "c1"])
            self.assertGreaterEqual(results[0].score, results[1].score)


if __name__ == "__main__":
    unittest.main()
