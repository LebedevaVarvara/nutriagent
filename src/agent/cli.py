# интерфейс

import shlex
from typing import Callable

from agent import logic
from agent.chat import ChatSession
from agent.llm import LLMConfig, LLMError
from agent.storage import AppState

Handler = Callable[[AppState, list[str]], str]


def _run_chat() -> None:
    try:
        config = LLMConfig.from_env()
    except LLMError as exc:
        print(f"Ошибка: {exc}")
        return

    session = ChatSession(config)
    print("Чат запущен. Введите /clear для очистки истории или /exit для выхода.")

    while True:
        try:
            raw = input("chat> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nВыход из чата.")
            return

        if not raw:
            continue

        if raw.startswith("/"):
            command = raw.split()[0].lower()
            if command == "/exit":
                print("Выход из чата.")
                return
            if command == "/clear":
                session.clear()
                print("История чата очищена.")
                continue
            if command == "/help":
                print("Команды чата: /clear — очистить историю, /exit — выйти.")
                continue
            print(f"Неизвестная команда чата: {command}. Доступны /clear, /exit, /help.")
            continue

        try:
            answer = session.ask(raw)
        except LLMError as exc:
            print(f"Ошибка: {exc}")
            continue

        print(answer)


def run_agent() -> None:
    state = AppState()

    commands: dict[str, tuple[Handler, str, str]] = {
        "profile": (
            logic.op_set_profile,
            "profile <пол> <возраст> <вес> <рост> <активность>",
            "Настроить профиль",
        ),
        "eat": (logic.op_eat, "eat <продукт> <граммы>", "Записать еду из локальной базы"),
        "find": (logic.op_find, "find <продукт> <граммы>", "Найти продукт в интернете и записать"),
        "water": (logic.op_water, "water <мл>", "Записать воду"),
        "status": (logic.op_status, "status", "Показать прогресс за день"),
    }

    print("Добро пожаловать в NutriAgent!")
    print("Введите 'help' для списка команд или 'exit' для выхода.\n")

    try:
        while True:
            try:
                raw_input = input("nutri> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nДо встречи!")
                break

            if not raw_input:
                continue

            try:
                parts = shlex.split(raw_input)
            except ValueError:
                print("Ошибка: неверный формат ввода (проверьте кавычки).")
                continue

            cmd, args = parts[0].lower(), parts[1:]

            if cmd in ["exit", "quit"]:
                print("До встречи!")
                break

            if cmd == "help":
                print("\nДоступные команды:")
                for cmd_info in commands.values():
                    print(f"  {cmd_info[1]:<40} - {cmd_info[2]}")
                print(f"  {'chat':<40} - Войти в режим чата с языковой моделью")
                print(f"  {'help':<40} - Показать эту справку")
                print(f"  {'exit':<40} - Выйти из программы\n")
                continue

            if cmd == "chat":
                _run_chat()
                continue

            if cmd not in commands:
                print(f"Ошибка: неизвестная команда '{cmd}'. Введите 'help'.")
                continue

            handler = commands[cmd][0]
            try:
                result = handler(state, args)
                print(result)
            except ValueError as e:
                print(f"Ошибка: {e}")
    finally:
        state.save()
