import unittest
from decimal import Decimal

from vertice.domain import compound, rolling_inflation, simulate
from vertice.db import validate_rows


class CalculationTests(unittest.TestCase):
    def test_compounding_is_not_sum(self):
        self.assertEqual(compound([10, 10]), Decimal("1.21"))

    def test_power_and_replacement_cost_are_different(self):
        result = simulate(1000, [10, 10])
        self.assertEqual(result["purchasing_power"], 826.45)
        self.assertEqual(result["equivalent_amount"], 1210)
        self.assertEqual(result["loss"], 173.55)

    def test_deflation_increases_power(self):
        self.assertGreater(simulate(1000, [-1])["purchasing_power"], 1000)

    def test_rolling_requires_twelve_points(self):
        points = [{"date": f"2025-{m:02}-01", "value": 1} for m in range(1, 13)]
        self.assertEqual(rolling_inflation(points[:11]), [])
        self.assertEqual(len(rolling_inflation(points)), 1)
        self.assertEqual(rolling_inflation(points)[0]["value"], 12.68)

    def test_invalid_compound_rates_rejected(self):
        for value in [float("nan"), float("inf"), -100, -101]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                compound([value])

    def test_duplicate_date_rejected(self):
        row = {"data": "01/01/2025", "valor": "0.3"}
        with self.assertRaises(ValueError):
            validate_rows([row, row], "ipca")

    def test_monthly_gap_rejected(self):
        with self.assertRaises(ValueError):
            validate_rows([{"data": "01/01/2025", "valor": "0.3"}, {"data": "01/03/2025", "valor": "0.4"}], "ipca")

    def test_invalid_source_values_rejected(self):
        for value in ["NaN", "Infinity", "-100"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rows([{"data": "01/01/2025", "valor": value}], "ipca")

    def test_sorting_and_decimal_comma(self):
        points = validate_rows([{"data": "01/02/2025", "valor": "0,4"}, {"data": "01/01/2025", "valor": "0.3"}], "ipca")
        self.assertEqual(points[0]["date"], "2025-01-01")
        self.assertEqual(points[1]["value"], 0.4)
