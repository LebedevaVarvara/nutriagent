import unittest
from unittest.mock import patch

import httpx

from agent.chat import SYSTEM_PROMPT, ChatSession
from agent.llm import LLMConfig, LLMError


def make_session(history=None):
    config = LLMConfig(
        base_url="https://api.example.com/v1",
        model="test-model",
        api_key="secret",
        timeout=5.0,
    )
    return ChatSession(config, history or [])


class TestChatSession(unittest.TestCase):
    def test_build_messages_order(self):
        session = make_session(
            [
                {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "a1"},
            ]
        )
        messages = session.build_messages("u2")
        self.assertEqual(
            messages,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "a1"},
                {"role": "user", "content": "u2"},
            ],
        )

    @patch("agent.chat.chat_completion", return_value="Ответ модели")
    def test_ask_success_updates_history(self, mock_completion):
        session = make_session()
        answer = session.ask("Привет")
        self.assertEqual(answer, "Ответ модели")
        self.assertEqual(
            session.history,
            [
                {"role": "user", "content": "Привет"},
                {"role": "assistant", "content": "Ответ модели"},
            ],
        )
        called_messages = mock_completion.call_args.args[0]
        self.assertEqual(
            called_messages,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "Привет"},
            ],
        )

    @patch("agent.chat.chat_completion", return_value="Второй ответ")
    def test_second_request_contains_previous_exchange(self, mock_completion):
        session = make_session(
            [
                {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "a1"},
            ]
        )
        session.ask("u2")
        called_messages = mock_completion.call_args.args[0]
        self.assertEqual(
            called_messages,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "a1"},
                {"role": "user", "content": "u2"},
            ],
        )

    def test_clear_history(self):
        session = make_session([{"role": "user", "content": "u1"}])
        session.clear()
        self.assertEqual(session.history, [])
        self.assertEqual(
            session.build_messages("u2")[0],
            {"role": "system", "content": SYSTEM_PROMPT},
        )

    @patch("agent.chat.chat_completion")
    def test_empty_message_not_sent(self, mock_completion):
        session = make_session()
        with self.assertRaises(LLMError):
            session.ask("   ")
        mock_completion.assert_not_called()
        self.assertEqual(session.history, [])

    @patch("agent.chat.chat_completion", side_effect=LLMError("API error"))
    def test_failure_does_not_change_history(self, mock_completion):
        history = [
            {"role": "user", "content": "u1"},
            {"role": "assistant", "content": "a1"},
        ]
        session = make_session(history.copy())
        with self.assertRaises(LLMError):
            session.ask("u2")
        self.assertEqual(session.history, history)

    def test_ask_with_http_mock_client(self):
        def handler(request):
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "Ответ"}}]},
            )

        transport = httpx.MockTransport(handler)
        session = make_session()
        with httpx.Client(transport=transport) as client:
            answer = session.ask("Привет", client=client)
        self.assertEqual(answer, "Ответ")
        self.assertEqual(len(session.history), 2)


if __name__ == "__main__":
    unittest.main()
