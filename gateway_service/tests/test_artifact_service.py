import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.artifact_service import (  # noqa: E402
    ArtifactValidationError,
    load_artifacts_for_pack,
)


class TestArtifactService(unittest.TestCase):
    def test_load_artifacts_for_real_pack(self) -> None:
        artifacts = load_artifacts_for_pack("cambridge_1820_1914")
        self.assertGreaterEqual(len(artifacts), 1)
        self.assertTrue(
            any(item.id == "cambridge_built_for_the_few" for item in artifacts)
        )

    def test_malformed_yaml_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packs_root = Path(tmpdir)
            pack_dir = packs_root / "bad_pack" / "artifacts"
            pack_dir.mkdir(parents=True)
            (pack_dir / "bad.yaml").write_text("id: x\ntitle: [", encoding="utf-8")

            old_packs_root = os.environ.get("PACKS_ROOT")
            os.environ["PACKS_ROOT"] = str(packs_root)
            try:
                with self.assertRaises(ArtifactValidationError):
                    load_artifacts_for_pack("bad_pack")
            finally:
                if old_packs_root is None:
                    os.environ.pop("PACKS_ROOT", None)
                else:
                    os.environ["PACKS_ROOT"] = old_packs_root

    def test_missing_required_field_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packs_root = Path(tmpdir)
            pack_dir = packs_root / "bad_pack" / "artifacts"
            pack_dir.mkdir(parents=True)
            (pack_dir / "bad.yaml").write_text(
                "id: x\n"
                "title: T\n"
                "teaser: Teaser\n"
                "snippet: Snippet\n"
                "source_id: sid\n"
                "source_path: p\n",
                encoding="utf-8",
            )

            old_packs_root = os.environ.get("PACKS_ROOT")
            os.environ["PACKS_ROOT"] = str(packs_root)
            try:
                with self.assertRaises(ArtifactValidationError):
                    load_artifacts_for_pack("bad_pack")
            finally:
                if old_packs_root is None:
                    os.environ.pop("PACKS_ROOT", None)
                else:
                    os.environ["PACKS_ROOT"] = old_packs_root


if __name__ == "__main__":
    unittest.main()
