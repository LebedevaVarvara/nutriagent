import json
import unittest
from unittest.mock import patch

import httpx

from agent.llm import LLMConfig, LLMError, chat_completion, extract_text


def make_config(**overrides):
    defaults = {
        "base_url": "https://api.example.com/v1",
        "model": "test-model",
        "api_key": "secret",
        "timeout": 5.0,
    }
    defaults.update(overrides)
    return LLMConfig(**defaults)


class TestLLMConfig(unittest.TestCase):
    @patch.dict(
        "os.environ",
        {
            "LLM_BASE_URL": "https://api.example.com/v1/",
            "LLM_MODEL": "m",
            "LLM_API_KEY": "k",
            "LLM_TIMEOUT": "10",
        },
        clear=False,
    )
    def test_from_env_success(self):
        cfg = LLMConfig.from_env()
        self.assertEqual(cfg.base_url, "https://api.example.com/v1")
        self.assertEqual(cfg.model, "m")
        self.assertEqual(cfg.api_key, "k")
        self.assertEqual(cfg.timeout, 10.0)

    @patch.dict("os.environ", {}, clear=True)
    def test_from_env_missing(self):
        with self.assertRaises(LLMError) as exc:
            LLMConfig.from_env()
        self.assertIn("LLM_BASE_URL", str(exc.exception))

    @patch.dict(
        "os.environ",
        {
            "LLM_BASE_URL": "https://api.example.com/v1",
            "LLM_MODEL": "m",
            "LLM_API_KEY": "k",
            "LLM_TIMEOUT": "abc",
        },
        clear=True,
    )
    def test_from_env_invalid_timeout(self):
        with self.assertRaises(LLMError):
            LLMConfig.from_env()

    @patch.dict(
        "os.environ",
        {
            "LLM_BASE_URL": "https://api.example.com/v1",
            "LLM_MODEL": "m",
            "LLM_API_KEY": "k",
            "LLM_TIMEOUT": "0",
        },
        clear=True,
    )
    def test_from_env_non_positive_timeout(self):
        with self.assertRaises(LLMError):
            LLMConfig.from_env()


class TestExtractText(unittest.TestCase):
    def test_valid(self):
        data = {"choices": [{"message": {"content": " Ответ "}}]}
        self.assertEqual(extract_text(data), "Ответ")

    def test_invalid_variants(self):
        bad = [
            None,
            [],
            {},
            {"choices": []},
            {"choices": [None]},
            {"choices": [{}]},
            {"choices": [{"message": None}]},
            {"choices": [{"message": {"content": None}}]},
            {"choices": [{"message": {"content": 123}}]},
            {"choices": [{"message": {"content": "   "}}]},
        ]
        for item in bad:
            with self.subTest(item=item):
                self.assertIsNone(extract_text(item))


class TestChatCompletion(unittest.TestCase):
    def test_success(self):
        captured = {}

        def handler(request):
            captured["method"] = request.method
            captured["url"] = str(request.url)
            captured["auth"] = request.headers.get("authorization")
            captured["payload"] = json.loads(request.content)
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "  Привет  "}}]},
            )

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client:
            answer = chat_completion(
                [{"role": "user", "content": "hi"}],
                make_config(),
                client=client,
            )

        self.assertEqual(answer, "Привет")
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(
            captured["url"],
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(captured["auth"], "Bearer secret")
        self.assertEqual(
            captured["payload"],
            {
                "model": "test-model",
                "messages": [{"role": "user", "content": "hi"}],
            },
        )

    def test_timeout(self):
        def handler(request):
            raise httpx.TimeoutException("Timeout")

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(LLMError) as exc,
        ):
            chat_completion([], make_config(), client=client)
        self.assertIn("таймаут", str(exc.exception).lower())

    def test_request_error(self):
        def handler(request):
            raise httpx.ConnectError("Network error")

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(LLMError),
        ):
            chat_completion([], make_config(), client=client)

    def test_http_error(self):
        def handler(request):
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(LLMError) as exc,
        ):
            chat_completion([], make_config(), client=client)
        self.assertIn("500", str(exc.exception))

    def test_invalid_json(self):
        def handler(request):
            return httpx.Response(200, text="not json")

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(LLMError) as exc,
        ):
            chat_completion([], make_config(), client=client)
        self.assertIn("JSON", str(exc.exception))

    def test_empty_content(self):
        def handler(request):
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "   "}}]},
            )

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(LLMError),
        ):
            chat_completion([], make_config(), client=client)


if __name__ == "__main__":
    unittest.main()
