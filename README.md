# NutriAgent — консольный помощник по питанию

## Технологический стек
- **Язык:** Python 3.9+
- **Среда выполнения:** CPython
- **Менеджер зависимостей:** pip (venv)
- **Библиотеки:** `httpx` (сетевые запросы)
- **Линтер и форматтер:** Ruff
- **Тестирование:** unittest + coverage
- **Хранение данных:** локальный файл `state.json`

## Подготовка окружения и запуск
1. Клонируйте репозиторий: `git clone <ссылка>`
2. Создайте виртуальное окружение: `python3 -m venv .venv`
3. Активируйте его: `source .venv/bin/activate`
4. Установите зависимости: `pip install ruff coverage httpx`
5. Создайте файл `.env` (исключён из Git) с переменными окружения (см. ниже)
6. Запустите приложение: `PYTHONPATH=src python -m agent`

## Настройки окружения

| Переменная | Назначение | Пример |
|---|---|---|
| `USDA_API_KEY` | Ключ USDA FoodData Central | `DEMO_KEY` |
| `LLM_BASE_URL` | Базовый адрес OpenAI-совместимого API Chat Completions | `https://api.openai.com/v1` |
| `LLM_MODEL` | Идентификатор модели | `gpt-4o-mini` |
| `LLM_API_KEY` | Ключ API языковой модели | `sk-your-api-key` |
| `LLM_TIMEOUT` | Таймаут запроса к модели в секундах (по умолчанию 30) | `30` |

Пример `.env` (не коммитить; шаблон `sk-your-api-key` нужно заменить на собственный ключ провайдера):

```dotenv
USDA_API_KEY=DEMO_KEY
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-your-api-key
LLM_TIMEOUT=30