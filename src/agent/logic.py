# проверяет данные и выполняет команды

import math

from agent.api import ApiError, fetch_product_kcal
from agent.models import UserProfile
from agent.storage import AppState


def op_set_profile(state: AppState, args: list[str]) -> str:
    if len(args) != 5:
        raise ValueError("Формат: profile <пол> <возраст> <вес_кг> <рост_см> <активность>")
    sex, age_str, weight_str, height_str, activity = args
    try:
        age_int = int(age_str)
        weight_float = float(weight_str)
        height_float = float(height_str)
    except ValueError:
        raise ValueError("Возраст, вес и рост должны быть числами.") from None

    if not math.isfinite(weight_float) or not math.isfinite(height_float):
        raise ValueError("Вес и рост должны быть конечными числами.")

    profile = UserProfile(
        sex=sex, age=age_int, weight=weight_float, height=height_float, activity=activity
    )
    state.set_profile(profile)
    n = state.norms
    return (
        f"Профиль сохранен!\nВаша норма: {n['calories']} ккал, "
        f"Б: {n['proteins']}г, Ж: {n['fats']}г, У: {n['carbs']}г. "
        f"Вода: {n['water']} мл."
    )


def op_eat(state: AppState, args: list[str]) -> str:
    if not state.profile:
        raise ValueError("Сначала настройте профиль командой 'profile'.")
    if len(args) < 2:
        raise ValueError("Формат: eat <продукт> <граммы>")

    try:
        grams = float(args[-1])
    except ValueError:
        raise ValueError("Граммы должны быть числом.") from None

    if not math.isfinite(grams) or grams <= 0:
        raise ValueError("Количество грамм должно быть положительным конечным числом.")

    food_name = " ".join(args[:-1]).strip().lower()
    if not food_name:
        raise ValueError("Название продукта не может быть пустым.")

    if food_name not in state.food_db:
        available = ", ".join(state.food_db.keys())
        raise ValueError(f"Продукт '{food_name}' не найден. Доступные: {available}")

    kcal_per_100g = state.food_db[food_name]
    eaten_kcal = (kcal_per_100g / 100) * grams

    # ОСТАВЛЯЕМ ПРОВЕРКУ: защита от превышения нормы
    remain = state.norms["calories"] - state.today_food_kcal
    if eaten_kcal > remain:
        raise ValueError(
            f"Вы пытаетесь съесть {round(eaten_kcal)} ккал, "
            f"но у вас осталось только {round(remain)} ккал! Отменено."
        )

    state.today_food_kcal += eaten_kcal

    remain_after = state.norms["calories"] - state.today_food_kcal
    return (
        f"Записано: {food_name} ({grams}г) = {round(eaten_kcal)} ккал. "
        f"Съедено за день: {round(state.today_food_kcal)} ккал. "
        f"Осталось: {round(remain_after)} ккал."
    )


def op_water(state: AppState, args: list[str]) -> str:
    if not state.profile:
        raise ValueError("Сначала настройте профиль командой 'profile'.")
    if len(args) != 1:
        raise ValueError("Формат: water <миллилитры>")
    try:
        ml = float(args[0])
    except ValueError:
        raise ValueError("Миллилитры должны быть числом.") from None
    if not math.isfinite(ml) or ml <= 0:
        raise ValueError("Количество воды должно быть положительным конечным числом.")
    state.today_water_ml += ml
    remain = state.norms["water"] - state.today_water_ml
    if remain > 0:
        return (
            f"Выпито {int(ml)} мл. Всего: {int(state.today_water_ml)} мл "
            f"из {int(state.norms['water'])} мл. Осталось: {int(remain)} мл."
        )
    return f"Выпито {int(ml)} мл. Всего: {int(state.today_water_ml)} мл. Вы выполнили норму воды!"


def op_status(state: AppState, args: list[str]) -> str:
    if not state.profile:
        return "Профиль не настроен. Используйте команду 'profile'."
    n = state.norms
    return (
        f"--- Статус на сегодня ---\n"
        f"Калории: съедено {round(state.today_food_kcal)} / {n['calories']} ккал\n"
        f"Вода: выпито {int(state.today_water_ml)} / {int(n['water'])} мл"
    )


def op_find(state: AppState, args: list[str]) -> str:
    if not state.profile:
        raise ValueError("Сначала настройте профиль командой 'profile'.")
    if len(args) < 2:
        raise ValueError("Формат: find <продукт> <граммы>")

    try:
        grams = float(args[-1])
    except ValueError:
        raise ValueError("Граммы должны быть числом.") from None

    if not math.isfinite(grams) or grams <= 0:
        raise ValueError("Количество грамм должно быть положительным конечным числом.")

    product_query = " ".join(args[:-1]).strip()
    if not product_query:
        raise ValueError("Название продукта не может быть пустым.")

    try:
        name, kcal_100g = fetch_product_kcal(product_query)

        eaten_kcal = (kcal_100g / 100) * grams

        # ОСТАВЛЯЕМ ПРОВЕРКУ: защита от превышения нормы
        remain = state.norms["calories"] - state.today_food_kcal
        if eaten_kcal > remain:
            raise ValueError(
                f"Вы пытаетесь съесть {round(eaten_kcal)} ккал, "
                f"но у вас осталось только {round(remain)} ккал! Отменено."
            )

        state.today_food_kcal += eaten_kcal
        remain_after = state.norms["calories"] - state.today_food_kcal

        return (
            f"Найдено в базе: {name} ({kcal_100g} ккал/100г).\n"
            f"Записано: {grams}г = {round(eaten_kcal)} ккал.\n"
            f"Съедено за день: {round(state.today_food_kcal)} ккал. "
            f"Осталось: {round(remain_after)} ккал."
        )
    except ApiError as e:
        raise ValueError(str(e)) from None
