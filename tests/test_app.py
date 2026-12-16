import os
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import logic
from agent.models import UserProfile
from agent.storage import AppState


class TestNutriAgent(unittest.TestCase):
    def setUp(self):
        self.test_file = "test_state.json"
        self.state = AppState(filepath=self.test_file)
        self.state.profile = None
        self.state.norms = {}
        self.state.today_food_kcal = 0.0
        self.state.today_water_ml = 0.0

    def tearDown(self):
        if Path(self.test_file).exists():
            os.remove(self.test_file)

    def test_profile_calculation(self):
        profile = UserProfile(sex="ж", age=25, weight=60, height=165, activity="средняя")
        norms = profile.calculate_norms()
        self.assertEqual(norms["calories"], 2085)
        self.assertEqual(norms["water"], 1800)

    def test_invalid_profile(self):
        with self.assertRaises(ValueError):
            UserProfile(sex="неизвестно", age=25, weight=60, height=165, activity="средняя")

    def test_logic_add_food(self):
        logic.op_set_profile(self.state, ["ж", "25", "60", "165", "средняя"])
        logic.op_eat(self.state, ["яблоко", "100"])
        self.assertAlmostEqual(self.state.today_food_kcal, 52.0)

    def test_logic_invalid_food(self):
        logic.op_set_profile(self.state, ["ж", "25", "60", "165", "средняя"])
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["банан", "-100"])

    def test_save_and_load(self):
        logic.op_set_profile(self.state, ["ж", "25", "60", "165", "средняя"])
        logic.op_eat(self.state, ["банан", "100"])
        self.state.save()

        new_state = AppState(filepath=self.test_file)
        self.assertIsNotNone(new_state.profile)
        self.assertAlmostEqual(new_state.today_food_kcal, 90.0)

    @patch("agent.logic.fetch_product_kcal")
    def test_op_find(self, mock_fetch):
        mock_fetch.return_value = ("Гречка", 343.0)
        logic.op_set_profile(self.state, ["ж", "25", "60", "165", "средняя"])

        result = logic.op_find(self.state, ["гречка", "200"])

        self.assertIn("Найдено в базе: Гречка", result)
        self.assertAlmostEqual(self.state.today_food_kcal, 686.0)
