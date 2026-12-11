import csv
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".vendor"))
from vertice.app import create_app
from vertice.db import ROOT, connect, initialize


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite"
        self.app = create_app(self.path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_official_snapshot_counts_and_health(self):
        result = self.client.get("/api/health").get_json()
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(result["observations"], 2500)

    def test_historical_inflation_2025(self):
        result = self.client.get("/api/overview").get_json()
        self.assertEqual(result["kpis"]["ipca"]["value"], 4.26)
        self.assertEqual(len(result["chart"]), 12)
        self.assertEqual(result["mode"], "historical_snapshot")

    def test_all_periods_have_requested_months(self):
        for months in (12, 24, 36):
            result = self.client.get(f"/api/overview?months={months}").get_json()
            self.assertEqual(len(result["chart"]), months)
            self.assertTrue(all(p["selic"] is not None and p["usd"] is not None for p in result["chart"]))

    def test_invalid_period_is_400(self):
        self.assertEqual(self.client.get("/api/overview?months=13").status_code, 400)

    def test_dates_filter_and_range_validation(self):
        result = self.client.get("/api/series/ipca?start=2025-02-01&end=2025-03-01").get_json()
        self.assertEqual(result["count"], 2)
        self.assertEqual(self.client.get("/api/series/ipca?start=oops").status_code, 400)
        self.assertEqual(self.client.get("/api/series/ipca?start=2025-12-01&end=2025-01-01").status_code, 400)

    def test_unknown_series_and_endpoint(self):
        self.assertEqual(self.client.get("/api/series/fake").status_code, 404)
        response = self.client.get("/api/nope")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(response.is_json)

    def test_csv_contains_original_observations(self):
        response = self.client.get("/api/export.csv?months=12")
        rows = list(csv.DictReader(io.StringIO(response.data.decode("utf-8-sig"))))
        ipca = [r for r in rows if r["serie"] == "ipca"]
        self.assertEqual(len(ipca), 12)
        self.assertEqual(ipca[0]["valor"], "0.16")
        self.assertEqual(ipca[0]["codigo_sgs"], "433")
        self.assertTrue(all(r["data"] >= "2025-01-01" for r in rows))

    def test_simulator_matches_overview(self):
        overview = self.client.get("/api/overview?months=24").get_json()
        response = self.client.post("/api/simulate", json={"amount": 1000, "months": 24})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["purchasing_power"], overview["kpis"]["purchasing"]["purchasing_power"])

    def test_simulation_validation(self):
        for payload in [{"amount": -1}, {"amount": True}, {"amount": "100"}, {"amount": 1e12}, {"amount": 1000, "months": 12.0}, {"amount": 1000, "months": True}, [], {}]:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post("/api/simulate", json=payload).status_code, 400)

    def test_foreign_origin_cannot_write(self):
        response = self.client.post("/api/simulate", json={"amount": 1000}, headers={"Origin": "https://foreign.example"})
        self.assertEqual(response.status_code, 403)

    def test_save_analysis_persists_across_app_creation(self):
        title = "<script>alert(1)</script>"
        response = self.client.post("/api/investigations", json={"title": title, "months": 24})
        self.assertEqual(response.status_code, 201)
        new_client = create_app(self.path).test_client()
        items = new_client.get("/api/investigations").get_json()["investigations"]
        self.assertEqual(items[0]["title"], title)
        self.assertEqual(items[0]["period"], 24)
        self.assertEqual(new_client.delete(f"/api/investigations/{items[0]['id']}").status_code, 204)
        self.assertEqual(new_client.get("/api/investigations").get_json()["investigations"], [])
        self.assertEqual(new_client.delete("/api/investigations/99999").status_code, 404)

    def test_idempotent_ingestion(self):
        initialize(self.path)
        with connect(self.path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        self.assertEqual(count, self.client.get("/api/health").get_json()["observations"])

    def test_tampered_snapshot_rejected_without_database_changes(self):
        folder = Path(self.temp.name) / "snapshots"
        shutil.copytree(ROOT / "data" / "snapshots", folder)
        (folder / "ipca.json").write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            initialize(self.path, folder)
        self.assertEqual(self.client.get("/api/overview").get_json()["kpis"]["ipca"]["value"], 4.26)

    def test_investment_projection_endpoint(self):
        response = self.client.post("/api/investments/simulate", json={"amount": 1000, "rate": 1, "rate_period": "monthly", "months": 12})
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["final_balance"], 1126.83)
        self.assertEqual(len(data["monthly"]), 12)
        self.assertEqual(data["yearly"][0]["interest"], 126.83)

    def test_investment_invalid_json_and_external_origin(self):
        for payload in ([], {}, {"amount": 1000, "rate": 1, "months": 12.5}):
            self.assertEqual(self.client.post("/api/investments/simulate", json=payload).status_code, 400)
        result = self.client.post("/api/investments/simulate", json={"amount": 1000, "rate": 1}, headers={"Origin": "https://foreign.example"})
        self.assertEqual(result.status_code, 403)

    def test_security_headers_and_static_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn(b"app.js", response.data)
        response.close()


if __name__ == "__main__":
    unittest.main()
