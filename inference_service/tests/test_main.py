import asyncio
import os
import sys
import unittest
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

import httpx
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

    def test_chat_requests_can_overlap_on_one_event_loop(self) -> None:
        both_started = Barrier(2, timeout=3)

        def blocking_completion(**kwargs):
            # Neither call can finish until the other enters the model client.
            both_started.wait()
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="ok"),
                        finish_reason="stop",
                    )
                ]
            )

        async def send_requests():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main.app),
                base_url="http://test",
            ) as client:
                return await asyncio.gather(
                    *(
                        client.post(
                            "/chat/", json={"message": "Test", "chat_history": []}
                        )
                        for _ in range(2)
                    )
                )

        with patch.object(
            main.client.chat.completions,
            "create",
            side_effect=blocking_completion,
        ) as create:
            responses = asyncio.run(send_requests())

        self.assertEqual(create.call_count, 2)
        for response in responses:
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["response"], "ok")

    def test_trial_can_disable_sdk_retries_without_changing_default_client(self):
        from types import SimpleNamespace

        with patch.object(main.client, "with_options") as options:
            options.return_value.chat.completions.create.return_value = SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="ok"), finish_reason="stop"
                    )
                ]
            )
            response = self.client.post(
                "/chat/",
                json={
                    "message": "Test",
                    "chat_history": [],
                    "max_retries": 0,
                },
            )
        self.assertEqual(response.status_code, 200)
        options.assert_called_once_with(max_retries=0)

    def test_retry_override_is_bounded(self):
        for value in (-1, 3):
            response = self.client.post(
                "/chat/",
                json={
                    "message": "Test",
                    "chat_history": [],
                    "max_retries": value,
                },
            )
            self.assertEqual(response.status_code, 422)

    def test_chat_accepts_and_forwards_structured_output_fields(self) -> None:
        with (
            patch.object(main.client.chat.completions, "create") as create,
            patch.object(main, "reasoning_effort", "low"),
        ):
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
                                )(),
                                "finish_reason": "stop",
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
        self.assertEqual(response.json()["finish_reason"], "stop")
        _, kwargs = create.call_args
        self.assertEqual(kwargs["response_format"], {"type": "json_schema"})
        self.assertEqual(kwargs["max_tokens"], 321)
        self.assertEqual(kwargs["temperature"], 0.0)
        self.assertEqual(kwargs["top_p"], 1.0)
        self.assertEqual(kwargs["extra_body"], {"reasoning_effort": "low"})

    def test_chat_omits_reasoning_effort_when_not_configured(self) -> None:
        with (
            patch.object(main.client.chat.completions, "create") as create,
            patch.object(main, "reasoning_effort", None),
        ):
            create.return_value = type(
                "Response",
                (),
                {
                    "choices": [
                        type(
                            "Choice",
                            (),
                            {
                                "message": type("Message", (), {"content": "ok"})(),
                                "finish_reason": "stop",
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
                },
            )

        self.assertEqual(response.status_code, 200)
        _, kwargs = create.call_args
        self.assertNotIn("extra_body", kwargs)

    def test_metadata_reports_actual_runtime_configuration(self) -> None:
        with patch.object(main, "reasoning_effort", "low"):
            response = self.client.get("/metadata")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["model_name"], "test-model")
        self.assertEqual(response.json()["provider"], "openai")
        self.assertEqual(response.json()["sampling_source"], "explicit")
        self.assertEqual(response.json()["temperature"], 0.0)
        self.assertEqual(response.json()["top_p"], 1.0)
        self.assertEqual(response.json()["reasoning_effort"], "low")

    def test_sampling_configuration_rejects_out_of_range_values(self) -> None:
        with patch.dict(os.environ, {"TEST_SAMPLING_VALUE": "3"}):
            with self.assertRaisesRegex(RuntimeError, "between 0.0 and 2.0"):
                main.read_bounded_float(
                    "TEST_SAMPLING_VALUE",
                    default=0.0,
                    minimum=0.0,
                    maximum=2.0,
                )

    def test_reasoning_effort_rejects_unknown_values(self) -> None:
        with patch.dict(os.environ, {"LLM_REASONING_EFFORT": "minimal"}):
            with self.assertRaisesRegex(RuntimeError, "must be low, medium, high"):
                main.read_optional_reasoning_effort()


if __name__ == "__main__":
    unittest.main()
