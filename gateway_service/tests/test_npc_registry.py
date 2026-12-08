import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.config_loader import load_npc_profiles, load_prompt_profiles
from app.worldview.npc_registry import get_npc_registry


class TestNPCRegistry(unittest.TestCase):
    def tearDown(self) -> None:
        load_npc_profiles.cache_clear()
        load_prompt_profiles.cache_clear()
        get_npc_registry.cache_clear()

    def test_registry_loads_default_enabled_and_order(self) -> None:
        registry = get_npc_registry()
        enabled_ids = [npc.npc_id for npc in registry.list_enabled()]
        self.assertIn("cambridge", enabled_ids)
        self.assertIn("heidelberg", enabled_ids)
        self.assertEqual(registry.default_order(), ["cambridge", "heidelberg"])

    def test_duplicate_npc_id_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packs_root = Path(tmpdir)
            shared = packs_root / "_shared"
            shared.mkdir(parents=True)
            (shared / "prompt_profiles.yaml").write_text(
                "cambridge: {layer_1_priors: a, layer_2_context: b}\n"
                "heidelberg: {layer_1_priors: a, layer_2_context: b}\n",
                encoding="utf-8",
            )
            (shared / "npc_profiles.yaml").write_text(
                "npcs:\n"
                "  - npc_id: cambridge\n"
                "    display_name: One\n"
                "    pack_id: cambridge_1820_1914\n"
                "    prompt_profile_key: cambridge\n"
                "    enabled: true\n"
                "  - npc_id: cambridge\n"
                "    display_name: Two\n"
                "    pack_id: heidelberg_1840_1914\n"
                "    prompt_profile_key: heidelberg\n"
                "    enabled: true\n",
                encoding="utf-8",
            )
            (packs_root / "cambridge_1820_1914").mkdir()
            (packs_root / "heidelberg_1840_1914").mkdir()

            old_root = os.environ.get("PACKS_ROOT")
            os.environ["PACKS_ROOT"] = str(packs_root)
            load_npc_profiles.cache_clear()
            load_prompt_profiles.cache_clear()
            get_npc_registry.cache_clear()
            try:
                with self.assertRaises(ValueError):
                    get_npc_registry()
            finally:
                if old_root is None:
                    os.environ.pop("PACKS_ROOT", None)
                else:
                    os.environ["PACKS_ROOT"] = old_root

    def test_unknown_prompt_profile_key_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packs_root = Path(tmpdir)
            shared = packs_root / "_shared"
            shared.mkdir(parents=True)
            (shared / "prompt_profiles.yaml").write_text(
                "cambridge: {layer_1_priors: a, layer_2_context: b}\n",
                encoding="utf-8",
            )
            (shared / "npc_profiles.yaml").write_text(
                "npcs:\n"
                "  - npc_id: cambridge\n"
                "    display_name: One\n"
                "    pack_id: cambridge_1820_1914\n"
                "    prompt_profile_key: unknown_profile\n"
                "    enabled: true\n",
                encoding="utf-8",
            )
            (packs_root / "cambridge_1820_1914").mkdir()

            old_root = os.environ.get("PACKS_ROOT")
            os.environ["PACKS_ROOT"] = str(packs_root)
            load_npc_profiles.cache_clear()
            load_prompt_profiles.cache_clear()
            get_npc_registry.cache_clear()
            try:
                with self.assertRaises(ValueError):
                    get_npc_registry()
            finally:
                if old_root is None:
                    os.environ.pop("PACKS_ROOT", None)
                else:
                    os.environ["PACKS_ROOT"] = old_root

    def test_unknown_pack_id_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packs_root = Path(tmpdir)
            shared = packs_root / "_shared"
            shared.mkdir(parents=True)
            (shared / "prompt_profiles.yaml").write_text(
                "cambridge: {layer_1_priors: a, layer_2_context: b}\n",
                encoding="utf-8",
            )
            (shared / "npc_profiles.yaml").write_text(
                "npcs:\n"
                "  - npc_id: cambridge\n"
                "    display_name: One\n"
                "    pack_id: non_existent_pack\n"
                "    prompt_profile_key: cambridge\n"
                "    enabled: true\n",
                encoding="utf-8",
            )

            old_root = os.environ.get("PACKS_ROOT")
            os.environ["PACKS_ROOT"] = str(packs_root)
            load_npc_profiles.cache_clear()
            load_prompt_profiles.cache_clear()
            get_npc_registry.cache_clear()
            try:
                with self.assertRaises(ValueError):
                    get_npc_registry()
            finally:
                if old_root is None:
                    os.environ.pop("PACKS_ROOT", None)
                else:
                    os.environ["PACKS_ROOT"] = old_root


if __name__ == "__main__":
    unittest.main()
