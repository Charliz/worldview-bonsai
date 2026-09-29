import unittest
from pathlib import Path
import sys
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.llm_client import generate_text, get_llm_runtime_metadata


class TestLLMClient(unittest.IsolatedAsyncioTestCase):
    async def test_runtime_metadata_is_validated(self) -> None:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "provider": "nebius",
            "model_name": "test-model",
            "temperature": None,
            "top_p": None,
            "reasoning_effort": "low",
            "sampling_source": "provider_default",
        }
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch("app.worldview.llm_client.httpx.AsyncClient") as client_cls:
            client_cls.return_value.__aenter__.return_value = mock_client
            result = await get_llm_runtime_metadata()

        self.assertEqual(result.provider, "nebius")
        self.assertEqual(result.model_name, "test-model")
        self.assertEqual(result.reasoning_effort, "low")

    async def test_generate_text_forwards_optional_structured_output_fields(
        self,
    ) -> None:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": '{"message_text":"hello"}',
            "finish_reason": "stop",
        }

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response

        with patch("app.worldview.llm_client.httpx.AsyncClient") as client_cls:
            client_cls.return_value.__aenter__.return_value = mock_client
            result = await generate_text(
                system_prompt="system",
                user_prompt="user",
                response_format={"type": "json_schema"},
                max_tokens=350,
                max_retries=0,
            )

        self.assertEqual(result, '{"message_text":"hello"}')
        _, kwargs = mock_client.post.await_args
        self.assertEqual(kwargs["json"]["response_format"], {"type": "json_schema"})
        self.assertEqual(kwargs["json"]["max_tokens"], 350)
        self.assertEqual(kwargs["json"]["max_retries"], 0)

    async def test_generate_text_reports_truncated_completion(self) -> None:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": '{"message_text":"unfinished',
            "finish_reason": "length",
        }

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response

        with patch("app.worldview.llm_client.httpx.AsyncClient") as client_cls:
            client_cls.return_value.__aenter__.return_value = mock_client
            with self.assertRaisesRegex(HTTPException, "response was truncated"):
                await generate_text(
                    system_prompt="system",
                    user_prompt="user",
                    operation_name="Generator",
                )


if __name__ == "__main__":
    unittest.main()
