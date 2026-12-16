import os
from dataclasses import dataclass
from typing import Optional

import httpx


class LLMError(Exception):
    pass


@dataclass
class LLMConfig:
    base_url: str
    model: str
    api_key: str
    timeout: float = 30.0

    @classmethod
    def from_env(cls) -> "LLMConfig":
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        model = os.getenv("LLM_MODEL", "").strip()
        api_key = os.getenv("LLM_API_KEY", "").strip()
        timeout_raw = os.getenv("LLM_TIMEOUT", "30").strip()

        missing = [
            name
            for name, value in (
                ("LLM_BASE_URL", base_url),
                ("LLM_MODEL", model),
                ("LLM_API_KEY", api_key),
            )
            if not value
        ]
        if missing:
            raise LLMError(f"Не заданы настройки чата: {', '.join(missing)}.")

        try:
            timeout = float(timeout_raw)
        except ValueError:
            raise LLMError("LLM_TIMEOUT должен быть числом.") from None

        if timeout <= 0:
            raise LLMError("LLM_TIMEOUT должен быть положительным числом.")

        return cls(
            base_url=base_url.rstrip("/"),
            model=model,
            api_key=api_key,
            timeout=timeout,
        )


def extract_text(data: object) -> Optional[str]:
    if not isinstance(data, dict):
        return None

    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    choice = choices[0]
    if not isinstance(choice, dict):
        return None

    message = choice.get("message")
    if not isinstance(message, dict):
        return None

    content = message.get("content")
    if not isinstance(content, str):
        return None

    content = content.strip()
    return content or None


def chat_completion(
    messages: list[dict[str, str]],
    config: LLMConfig,
    client: Optional[httpx.Client] = None,
) -> str:
    url = f"{config.base_url}/chat/completions"
    payload = {"model": config.model, "messages": messages}
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }

    active_client = client or httpx.Client(timeout=config.timeout)

    try:
        response = active_client.post(url, json=payload, headers=headers)
        response.raise_for_status()

        try:
            data = response.json()
        except ValueError:
            raise LLMError("Сервер вернул некорректный JSON.") from None

        text = extract_text(data)
        if text is None:
            raise LLMError("Ответ модели не содержит пригодного текста.")

        return text

    except httpx.TimeoutException:
        raise LLMError("Превышено время ожидания ответа модели (таймаут).") from None
    except httpx.RequestError:
        raise LLMError("Сетевая ошибка при обращении к модели.") from None
    except httpx.HTTPStatusError as exc:
        raise LLMError(f"Ошибка сервера модели: HTTP {exc.response.status_code}.") from None
    finally:
        if client is None:
            active_client.close()
