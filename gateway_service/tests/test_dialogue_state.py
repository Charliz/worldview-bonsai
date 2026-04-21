import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.state.dialogue_state import DialogueStateStore, DialogueTurn


class TestDialogueStateStore(unittest.TestCase):
    def test_append_and_get_recent_turns(self) -> None:
        store = DialogueStateStore(max_turns_per_thread=5)
        for idx in range(4):
            store.append_turn(
                "s1",
                "a1",
                DialogueTurn(npc_id=f"n{idx}", display_name=f"N{idx}", message_text=f"m{idx}"),
            )

        recent = store.get_recent_turns("s1", "a1", limit=2)
        self.assertEqual([turn.message_text for turn in recent], ["m2", "m3"])

    def test_truncates_thread_to_max_turns(self) -> None:
        store = DialogueStateStore(max_turns_per_thread=3)
        for idx in range(6):
            store.append_turn(
                "s1",
                "a1",
                DialogueTurn(npc_id=f"n{idx}", display_name=f"N{idx}", message_text=f"m{idx}"),
            )

        all_turns = store.get_recent_turns("s1", "a1", limit=10)
        self.assertEqual([turn.message_text for turn in all_turns], ["m3", "m4", "m5"])

    def test_reset_session_clears_all_artifact_threads(self) -> None:
        store = DialogueStateStore(max_turns_per_thread=5)
        store.append_turn("s1", "a1", DialogueTurn(npc_id="n1", display_name="N1", message_text="m1"))
        store.append_turn("s1", "a2", DialogueTurn(npc_id="n2", display_name="N2", message_text="m2"))
        store.append_turn("s2", "a1", DialogueTurn(npc_id="n3", display_name="N3", message_text="m3"))

        store.reset_session("s1")

        self.assertEqual(store.get_recent_turns("s1", "a1", limit=10), [])
        self.assertEqual(store.get_recent_turns("s1", "a2", limit=10), [])
        self.assertEqual([turn.message_text for turn in store.get_recent_turns("s2", "a1", limit=10)], ["m3"])

    def test_reset_thread_clears_only_one_artifact_thread(self) -> None:
        store = DialogueStateStore(max_turns_per_thread=5)
        store.append_turn("s1", "a1", DialogueTurn(npc_id="n1", display_name="N1", message_text="m1"))
        store.append_turn("s1", "a2", DialogueTurn(npc_id="n2", display_name="N2", message_text="m2"))

        store.reset_thread("s1", "a1")

        self.assertEqual(store.get_recent_turns("s1", "a1", limit=10), [])
        self.assertEqual([turn.message_text for turn in store.get_recent_turns("s1", "a2", limit=10)], ["m2"])


if __name__ == "__main__":
    unittest.main()
