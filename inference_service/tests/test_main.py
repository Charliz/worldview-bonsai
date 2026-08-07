import unittest
import os
from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("MODEL_NAME", "test-model")

import main


class TestInferenceService(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(main.app)

    def test_chat_accepts_and_forwards_structured_output_fields(self) -> None:
        with patch.object(main.client.chat.completions, "create") as create:
            create.return_value = type(
                "Response",
                (),
                {
                    "choices": [
                        type(
                            "Choice",
                            (),
                            {
                                "message": type(
                                    "Message", (), {"content": '{"message_text":"ok"}'}
                                )()
                            },
                        )()
                    ]
                },
            )()
            response = self.client.post(
                "/chat/",
                json={
                    "message": "hello",
                    "chat_history": [{"role": "system", "text": "hi"}],
                    "response_format": {"type": "json_schema"},
                    "max_tokens": 321,
                },
            )

        self.assertEqual(response.status_code, 200)
        _, kwargs = create.call_args
        self.assertEqual(kwargs["response_format"], {"type": "json_schema"})
        self.assertEqual(kwargs["max_tokens"], 321)

    def test_metadata_reports_actual_runtime_configuration(self) -> None:
        response = self.client.get("/metadata")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["model_name"], "test-model")
        self.assertEqual(response.json()["provider"], "openai")
        self.assertEqual(response.json()["sampling_source"], "provider_default")
        self.assertIsNone(response.json()["temperature"])


if __name__ == "__main__":
    unittest.main()
