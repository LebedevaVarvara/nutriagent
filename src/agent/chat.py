from dataclasses import dataclass, field
from typing import Optional

import httpx

from agent.llm import LLMConfig, LLMError, chat_completion

SYSTEM_PROMPT = (
    "Ты — NutriAgent, дружелюбный помощник по питанию и здоровому "
    "образу жизни. Отвечай кратко и по делу на русском языке. "
    "Помогай пользователю считать калории, подбирать продукты, "
    "планировать рацион и питьевой режим. Не давай медицинских "
    "диагнозов; при серьёзных вопросах рекомендуй обратиться к врачу."
)


@dataclass
class ChatSession:
    config: LLMConfig
    history: list[dict[str, str]] = field(default_factory=list)

    def clear(self) -> None:
        self.history.clear()

    def build_messages(self, user_text: str) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.history)
        messages.append({"role": "user", "content": user_text})
        return messages

    def ask(
        self,
        user_text: str,
        client: Optional[httpx.Client] = None,
    ) -> str:
        text = user_text.strip()
        if not text:
            raise LLMError("Пустая реплика не отправляется.")

        messages = self.build_messages(text)
        answer = chat_completion(messages, self.config, client=client)

        self.history.append({"role": "user", "content": text})
        self.history.append({"role": "assistant", "content": answer})
        return answer
