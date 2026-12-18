import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

import httpx

from agent import logic
from agent.api import ApiError, fetch_product_kcal, get_api_key
from agent.models import UserProfile
from agent.storage import AppState


class TestModelsExtra(unittest.TestCase):
    def test_non_positive_values(self):
        for args in [
            ("м", 0, 80, 180, "средняя"),
            ("м", 30, 0, 180, "средняя"),
            ("м", 30, 80, 0, "средняя"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                UserProfile(*args)

    def test_invalid_activity(self):
        with self.assertRaises(ValueError):
            UserProfile("м", 30, 80, 180, "очень высокая")

    def test_male_norms(self):
        profile = UserProfile("м", 30, 80, 180, "высокая")
        norms = profile.calculate_norms()
        self.assertGreater(norms["calories"], 0)
        self.assertEqual(norms["water"], 2400)


class TestLogicExtra(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.tmpdir, "state.json")
        self.state = AppState(filepath=self.test_file)
        self.state.profile = None
        self.state.norms = {}
        self.state.today_food_kcal = 0.0
        self.state.today_water_ml = 0.0

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _set_profile(self):
        logic.op_set_profile(self.state, ["ж", "25", "60", "165", "средняя"])

    def test_set_profile_wrong_args(self):
        with self.assertRaises(ValueError):
            logic.op_set_profile(self.state, ["ж", "25"])

    def test_set_profile_non_numeric(self):
        with self.assertRaises(ValueError):
            logic.op_set_profile(self.state, ["ж", "abc", "60", "165", "средняя"])

    def test_set_profile_non_finite(self):
        with self.assertRaises(ValueError):
            logic.op_set_profile(self.state, ["ж", "25", "inf", "165", "средняя"])

    def test_eat_no_profile(self):
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["банан", "100"])

    def test_eat_wrong_args(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["банан"])

    def test_eat_bad_grams(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["банан", "abc"])

    def test_eat_non_positive_grams(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["банан", "0"])

    def test_eat_empty_product(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, [" ", "100"])

    def test_eat_unknown_product(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["неизвестно", "100"])

    def test_eat_exceeds_norm(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_eat(self.state, ["шоколад", "1000"])

    def test_water_success(self):
        self._set_profile()
        result = logic.op_water(self.state, ["1000"])
        self.assertIn("Выпито", result)
        self.assertEqual(self.state.today_water_ml, 1000)

    def test_water_exceeds_norm(self):
        self._set_profile()
        logic.op_water(self.state, ["2000"])
        result = logic.op_water(self.state, ["1000"])
        self.assertIn("выполнили норму", result)

    def test_water_no_profile(self):
        with self.assertRaises(ValueError):
            logic.op_water(self.state, ["1000"])

    def test_water_wrong_args(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_water(self.state, [])

    def test_water_bad_number(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_water(self.state, ["abc"])

    def test_water_non_positive(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_water(self.state, ["-1"])

    def test_status_no_profile(self):
        self.assertIn("не настроен", logic.op_status(self.state, []))

    def test_status_with_profile(self):
        self._set_profile()
        result = logic.op_status(self.state, [])
        self.assertIn("Статус на сегодня", result)

    @patch("agent.logic.fetch_product_kcal")
    def test_find_api_error(self, mock_fetch):
        mock_fetch.side_effect = ApiError("API error")
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_find(self.state, ["apple", "100"])

    def test_find_no_profile(self):
        with self.assertRaises(ValueError):
            logic.op_find(self.state, ["apple", "100"])

    def test_find_wrong_args(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_find(self.state, ["apple"])

    def test_find_bad_grams(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_find(self.state, ["apple", "abc"])

    def test_find_non_positive_grams(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_find(self.state, ["apple", "0"])

    def test_find_empty_product(self):
        self._set_profile()
        with self.assertRaises(ValueError):
            logic.op_find(self.state, [" ", "100"])


class TestApiExtra(unittest.TestCase):
    def setUp(self):
        patcher = patch("agent.api.get_api_key", return_value="test")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_get_api_key_from_env(self):
        env = patch.dict("os.environ", {"USDA_API_KEY": "env-key"})
        exists = patch("agent.api.os.path.exists", return_value=False)
        with env, exists:
            self.assertEqual(get_api_key(), "env-key")

    def test_get_api_key_default(self):
        env = patch.dict("os.environ", {}, clear=True)
        exists = patch("agent.api.os.path.exists", return_value=False)
        with env, exists:
            self.assertEqual(get_api_key(), "DEMO_KEY")

    def test_non_dict_response(self):
        def handler(request):
            return httpx.Response(200, json=[])

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_foods_not_list(self):
        def handler(request):
            return httpx.Response(200, json={"foods": "x"})

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_food_not_dict(self):
        def handler(request):
            return httpx.Response(200, json={"foods": [None]})

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_food_nutrients_not_list(self):
        def handler(request):
            return httpx.Response(
                200,
                json={"foods": [{"description": "Apple", "foodNutrients": "bad"}]},
            )

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_nutrient_not_dict(self):
        def handler(request):
            return httpx.Response(
                200,
                json={"foods": [{"description": "Apple", "foodNutrients": [None]}]},
            )

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_missing_kcal(self):
        def handler(request):
            return httpx.Response(
                200,
                json={
                    "foods": [
                        {
                            "description": "Apple",
                            "foodNutrients": [{"nutrientId": 1, "value": 1}],
                        }
                    ]
                },
            )

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_kcal_nan(self):
        def handler(request):
            return httpx.Response(
                200,
                text=(
                    '{"foods": [{"description": "Apple", '
                    '"foodNutrients": [{"nutrientId": 1008, '
                    '"value": NaN}]}]}'
                ),
                headers={"content-type": "application/json"},
            )

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)

    def test_request_error(self):
        def handler(request):
            raise httpx.ConnectError("Network error")

        transport = httpx.MockTransport(handler)
        with (
            httpx.Client(transport=transport) as client,
            self.assertRaises(ApiError),
        ):
            fetch_product_kcal("apple", client=client)


class TestStorageExtra(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.tmpdir, "state.json")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_save_os_error(self):
        state = AppState(filepath=self.test_file)
        with patch("builtins.open", side_effect=OSError("disk full")):
            state.save()

    def test_load_os_error(self):
        with open(self.test_file, "w", encoding="utf-8") as f:
            f.write("{}")
        with patch("builtins.open", side_effect=OSError("denied")):
            state = AppState(filepath=self.test_file)
        self.assertIsNone(state.profile)

    def test_set_profile_resets_today(self):
        state = AppState(filepath=self.test_file)
        state.today_food_kcal = 100.0
        state.today_water_ml = 200.0
        state.set_profile(UserProfile("ж", 25, 60, 165, "низкая"))
        self.assertEqual(state.today_food_kcal, 0.0)
        self.assertEqual(state.today_water_ml, 0.0)


if __name__ == "__main__":
    unittest.main()
