import os
import math
from typing import Optional
import httpx

class ApiError(Exception):
    pass

def get_api_key() -> str:
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("USDA_API_KEY="):
                    return line.split("=", 1)[1].strip()
    return os.getenv("USDA_API_KEY", "DEMO_KEY")

def fetch_product_kcal(
    product_name: str, 
    client: Optional[httpx.Client] = None
) -> tuple[str, float]:
    url = "https://api.nal.usda.gov/fdc/v1/foods/search"
    api_key = get_api_key()
    
    params = {
        "query": product_name,
        "api_key": api_key,
        "pageSize": 5,
        "dataType": ["Foundation", "SR Legacy"]
    }
    headers = {"User-Agent": "NutriAgent/1.0 (student project)"}
    
    active_client = client or httpx.Client(headers=headers, timeout=30.0, verify=True)
    
    try:
        response = active_client.get(url, params=params)
        response.raise_for_status()
        
        try:
            data = response.json()
        except ValueError:
            raise ApiError("Сервер вернул некорректный JSON.") from None
        
        if not isinstance(data, dict):
            raise ApiError("Некорректная структура данных (ожидался объект).")
            
        foods = data.get("foods", [])
        if not foods or not isinstance(foods, list):
            raise ApiError(f"Продукт '{product_name}' не найден в базе.")
            
        for food in foods:
            if not isinstance(food, dict):
                raise ApiError("Некорректная структура данных продукта (ожидался объект).")
                
            # ЗАЩИТА ОТ null в description
            name = food.get("description", "")
            if not isinstance(name, str):
                raise ApiError("Некорректный формат названия продукта (ожидалась строка).")
            name = name.strip()
            
            food_nutrients = food.get("foodNutrients", [])
            if not isinstance(food_nutrients, list):
                continue
                
            kcal = None
            for nutrient in food_nutrients:
                if not isinstance(nutrient, dict):
                    continue
                if nutrient.get("nutrientId") == 1008:
                    kcal = nutrient.get("value")
                    break
            
            if name and kcal is not None:
                if not isinstance(kcal, (int, float)) or not math.isfinite(kcal):
                    raise ApiError(f"Для '{product_name}' получено NaN.")
                return name, float(kcal)
                
        raise ApiError(f"Для продукта '{product_name}' не указана калорийность.")
        
    except httpx.TimeoutException:
        raise ApiError("Превышено время ожидания (таймаут).") from None
    except httpx.RequestError:
        raise ApiError("Сетевая ошибка.") from None
    except httpx.HTTPStatusError as exc:
        raise ApiError(f"Ошибка сервера: HTTP {exc.response.status_code}.") from None