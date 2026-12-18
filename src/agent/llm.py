import math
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

    def validate(self) -> None:
        if not self.base_url or any(ch.isspace() for ch in self.base_url):
            raise LLMError("Некорректный адрес LLM_BASE_URL.")
        if not self.base_url.isascii():
            raise LLMError("LLM_BASE_URL должен содержать только ASCII-символы.")

        try:
            parsed = httpx.URL(self.base_url)
        except (httpx.InvalidURL, ValueError):
            raise LLMError("Некорректный адрес LLM_BASE_URL.") from None

        if parsed.scheme not in ("http", "https") or not parsed.host:
            raise LLMError("LLM_BASE_URL должен содержать схему http/https и хост.")

        if not self.model or any(ch.isspace() for ch in self.model):
            raise LLMError("Некорректное имя модели LLM_MODEL.")
        if not self.model.isascii():
            raise LLMError("LLM_MODEL должен содержать только ASCII-символы.")

        if not self.api_key:
            raise LLMError("Не задан ключ LLM_API_KEY.")
        if not self.api_key.isascii() or any(ord(ch) < 33 or ord(ch) > 126 for ch in self.api_key):
            raise LLMError("LLM_API_KEY должен состоять из печатных ASCII-символов.")

        if (
            not isinstance(self.timeout, (int, float))
            or not math.isfinite(self.timeout)
            or self.timeout <= 0
        ):
            raise LLMError("LLM_TIMEOUT должен быть положительным конечным числом.")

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

        config = cls(
            base_url=base_url.rstrip("/"),
            model=model,
            api_key=api_key,
            timeout=timeout,
        )
        config.validate()
        return config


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
    config.validate()

    url = f"{config.base_url.rstrip('/')}/chat/completions"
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
    except (httpx.InvalidURL, UnicodeEncodeError):
        raise LLMError("Некорректные настройки подключения к модели.") from None
    finally:
        if client is None:
            active_client.close()
