import os
import unittest

from agent.storage import AppState


class TestStorage(unittest.TestCase):
    def setUp(self):
        # Создаем временный файл для тестов
        self.test_file = "test_state_tmp.json"
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def tearDown(self):
        # Удаляем после тестов
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_save_and_load(self):
        # Создаем стейт и меняем данные
        state = AppState(filepath=self.test_file)
        state.today_food_kcal = 1234.5
        state.today_water_ml = 2000.0

        # Сохраняем
        state.save()
        self.assertTrue(os.path.exists(self.test_file))

        # Загружаем в новый объект
        new_state = AppState(filepath=self.test_file)
        self.assertEqual(new_state.today_food_kcal, 1234.5)
        self.assertEqual(new_state.today_water_ml, 2000.0)

    def test_load_corrupted_file(self):
        # Создаем битый JSON файл
        with open(self.test_file, "w", encoding="utf-8") as f:
            f.write("{неверный json:")

        # Пытаемся загрузить. Программа не должна упасть, а должна создать пустой стейт
        state = AppState(filepath=self.test_file)
        self.assertEqual(state.today_food_kcal, 0)
