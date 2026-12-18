import unittest
from unittest.mock import patch

import httpx

from agent.api import ApiError, fetch_product_kcal


class TestApi(unittest.TestCase):
    @patch("agent.api.get_api_key")
    def test_success(self, mock_get_key):
        mock_get_key.return_value = "test_key"

        def handler(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.scheme, "https")  # ВЕРНУЛИ ПРОВЕРКУ HTTPS
            self.assertEqual(request.url.host, "api.nal.usda.gov")
            self.assertEqual(request.url.path, "/fdc/v1/foods/search")
            self.assertEqual(request.url.params.get("query"), "apple")
            self.assertEqual(request.url.params.get("api_key"), "test_key")
            self.assertEqual(request.url.params.get("pageSize"), "5")
            self.assertEqual(request.url.params.get_list("dataType"), ["Foundation", "SR Legacy"])

            return httpx.Response(
                200,
                json={
                    "foods": [
                        {
                            "description": "Apple",
                            "foodNutrients": [{"nutrientId": 1008, "value": 52.0}],
                        }
                    ]
                },
            )

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client:
            name, kcal = fetch_product_kcal("apple", client=client)
            self.assertEqual(name, "Apple")
            self.assertEqual(kcal, 52.0)

    def test_null_description(self):
        # ТЕСТ НА ТУ САМУЮ ОШИБКУ ПРЕПОДА
        def handler(request):
            return httpx.Response(200, json={"foods": [{"description": None, "foodNutrients": []}]})

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client, self.assertRaises(ApiError):
            fetch_product_kcal("apple", client=client)

    def test_timeout(self):
        def handler(request):
            raise httpx.TimeoutException("Timeout")

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client:
            with self.assertRaises(ApiError) as context:
                fetch_product_kcal("apple", client=client)
            self.assertIn("таймаут", str(context.exception).lower())

    def test_http_error(self):
        def handler(request):
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client:
            with self.assertRaises(ApiError) as context:
                fetch_product_kcal("apple", client=client)
            self.assertIn("404", str(context.exception))

    def test_invalid_json(self):
        def handler(request):
            return httpx.Response(200, text="Это не JSON")

        transport = httpx.MockTransport(handler)
        with httpx.Client(transport=transport) as client:
            with self.assertRaises(ApiError) as context:
                fetch_product_kcal("apple", client=client)
            self.assertIn("некорректный JSON", str(context.exception))
