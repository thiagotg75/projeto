import unittest
from decimal import Decimal

from vertice.investments import project_investment


class InvestmentTests(unittest.TestCase):
    def project(self, **overrides):
        return project_investment({"amount": 1000, "monthly_contribution": 0, "rate": 1, "rate_period": "monthly", "months": 12, **overrides})

    def test_one_percent_monthly_compounds_for_a_year(self):
        result = self.project()
        self.assertEqual(result["first_month_interest"], 10)
        self.assertEqual(result["final_balance"], 1126.83)
        self.assertEqual(result["first_year_interest"], 126.83)
        self.assertAlmostEqual(result["annual_rate_pct"], 12.6825030132, places=8)

    def test_annual_rate_is_converted_not_divided_by_twelve(self):
        result = self.project(rate=12, rate_period="annual")
        self.assertEqual(result["final_balance"], 1120)
        self.assertAlmostEqual(result["monthly_rate_pct"], 0.948879293458, places=10)
        self.assertEqual(result["first_month_interest"], 9.49)

    def test_contributions_happen_at_month_end(self):
        result = self.project(monthly_contribution=100, months=2)
        self.assertEqual(result["monthly"][0]["balance"], 1110)
        self.assertEqual(result["monthly"][1]["balance"], 1221.1)
        self.assertEqual(result["total_invested"], 1200)
        self.assertEqual(result["total_interest"], 21.1)

    def test_contributions_are_not_counted_as_interest(self):
        result = self.project(amount=0, monthly_contribution=100, months=1)
        self.assertEqual(result["final_balance"], 100)
        self.assertEqual(result["total_interest"], 0)

    def test_zero_rate_has_no_division_by_zero(self):
        result = self.project(rate=0, monthly_contribution=200, months=24)
        self.assertEqual(result["final_balance"], 5800)
        self.assertEqual(result["total_interest"], 0)
        self.assertEqual(result["monthly_rate_pct"], 0)

    def test_partial_year_is_explicit(self):
        result = self.project(months=15)
        self.assertEqual([row["months"] for row in result["yearly"]], [12, 3])
        self.assertEqual(result["yearly"][-1]["balance"], result["final_balance"])
        self.assertEqual(self.project(months=3)["first_year_months"], 3)

    def test_displayed_cash_flows_reconcile_to_cent(self):
        result = self.project(rate=12, rate_period="annual", monthly_contribution=123.45, months=37)
        for interval in ("monthly", "yearly"):
            interest = sum(Decimal(str(row["interest"])) for row in result[interval])
            self.assertEqual(interest, Decimal(str(result["total_interest"])))
        self.assertEqual(Decimal(str(result["final_balance"])), Decimal(str(result["total_invested"])) + Decimal(str(result["total_interest"])))

    def test_max_horizon_and_excessive_projection(self):
        result = self.project(amount=100000000, monthly_contribution=1000000, months=360, rate=0.5)
        self.assertEqual(len(result["monthly"]), 360)
        self.assertGreater(result["final_balance"], result["total_invested"])
        with self.assertRaises(ValueError):
            self.project(amount=100000000, monthly_contribution=1000000, months=360, rate=10)

    def test_invalid_inputs_are_rejected(self):
        invalid = [{"amount": True}, {"amount": -1}, {"amount": 1.001}, {"amount": 1e9}, {"amount": float("nan")}, {"monthly_contribution": -1}, {"monthly_contribution": "100"}, {"monthly_contribution": 1e7}, {"rate": -1}, {"rate": float("inf")}, {"rate": True}, {"rate": 11}, {"rate": 101, "rate_period": "annual"}, {"rate_period": []}, {"rate_period": "daily"}, {"months": 12.0}, {"months": True}, {"months": 0}, {"months": 361}, {"amount": 0, "monthly_contribution": 0}]
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.project(**values)
        for payload in ([], None, "hello", {}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                project_investment(payload)
