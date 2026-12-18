import json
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

    @patch("agent.chat.chat_completion")
    def test_empty_message_not_sent(self, mock_completion):
        session = make_session()
        with self.assertRaises(LLMError):
            session.ask("   ")
        mock_completion.assert_not_called()
        self.assertEqual(session.history, [])

    def test_full_context_scenarios_with_http_mock(self):
        responses = iter(
            [
                ("ok", "Ответ 1"),
                ("ok", "Ответ 2"),
                ("ok", "Ответ 3"),
                ("ok", "Ответ 4"),
                ("error", 500),
                ("ok", "Ответ 5"),
            ]
        )
        captured = []

        def handler(request):
            payload = json.loads(request.content)
            captured.append(payload["messages"])
            kind, value = next(responses)
            if kind == "error":
                return httpx.Response(value)
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": value}}]},
            )

        transport = httpx.MockTransport(handler)
        session = make_session()
        system_msg = {"role": "system", "content": SYSTEM_PROMPT}

        with httpx.Client(transport=transport) as client:
            # 1. Первая реплика
            self.assertEqual(session.ask("u1", client=client), "Ответ 1")
            self.assertEqual(
                captured[0],
                [
                    system_msg,
                    {"role": "user", "content": "u1"},
                ],
            )

            # 2. Вторая реплика после успешного ответа
            self.assertEqual(session.ask("u2", client=client), "Ответ 2")
            self.assertEqual(
                captured[1],
                [
                    system_msg,
                    {"role": "user", "content": "u1"},
                    {"role": "assistant", "content": "Ответ 1"},
                    {"role": "user", "content": "u2"},
                ],
            )

            # 3. Очистка заполненной истории и первая реплика после неё
            session.clear()
            self.assertEqual(session.ask("u3", client=client), "Ответ 3")
            self.assertEqual(
                captured[2],
                [
                    system_msg,
                    {"role": "user", "content": "u3"},
                ],
            )

            # Успешный обмен после очистки
            self.assertEqual(session.ask("u4", client=client), "Ответ 4")
            self.assertEqual(
                captured[3],
                [
                    system_msg,
                    {"role": "user", "content": "u3"},
                    {"role": "assistant", "content": "Ответ 3"},
                    {"role": "user", "content": "u4"},
                ],
            )

            # 4. Сбой после успешного обмена
            with self.assertRaises(LLMError):
                session.ask("u_fail", client=client)

            self.assertEqual(
                captured[4],
                [
                    system_msg,
                    {"role": "user", "content": "u3"},
                    {"role": "assistant", "content": "Ответ 3"},
                    {"role": "user", "content": "u4"},
                    {"role": "assistant", "content": "Ответ 4"},
                    {"role": "user", "content": "u_fail"},
                ],
            )
            self.assertEqual(
                session.history,
                [
                    {"role": "user", "content": "u3"},
                    {"role": "assistant", "content": "Ответ 3"},
                    {"role": "user", "content": "u4"},
                    {"role": "assistant", "content": "Ответ 4"},
                ],
            )

            # Новая реплика после сбоя: успешный обмен сохранён, сбойной нет
            self.assertEqual(session.ask("u5", client=client), "Ответ 5")
            self.assertEqual(
                captured[5],
                [
                    system_msg,
                    {"role": "user", "content": "u3"},
                    {"role": "assistant", "content": "Ответ 3"},
                    {"role": "user", "content": "u4"},
                    {"role": "assistant", "content": "Ответ 4"},
                    {"role": "user", "content": "u5"},
                ],
            )


if __name__ == "__main__":
    unittest.main()
