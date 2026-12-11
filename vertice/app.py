"""HTTP API and static application. No upstream network on the request path."""
import csv
import io
import math
import os
from datetime import date

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from vertice.db import CATALOG, ROOT, connect, initialize, observations
from vertice.domain import rolling_inflation, simulate
from vertice.investments import project_investment


def create_app(database=None):
    app = Flask(__name__, static_folder=str(ROOT / "web"), static_url_path="/static")
    app.config.update(DATABASE=str(database or os.getenv("DATABASE_PATH", ROOT / "data" / "vertice.sqlite")), MAX_CONTENT_LENGTH=8192)
    initialize(app.config["DATABASE"])

    def db():
        return connect(app.config["DATABASE"])

    def period():
        value = request.args.get("months", "12")
        if value not in {"12", "24", "36"}:
            raise ValueError("months deve ser 12, 24 ou 36.")
        return int(value)

    def reject_foreign_origin():
        origin = request.headers.get("Origin")
        if origin and origin != request.host_url.rstrip("/"):
            return jsonify(error="Origem não permitida."), 403
        return None

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ValueError)
    def invalid(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description), error.code
        return error

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/health")
    def health():
        with db() as conn:
            count = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        return jsonify(status="ok", observations=count, mode="historical_snapshot")

    @app.get("/api/overview")
    def overview():
        months = period()
        with db() as conn:
            raw = observations(conn, "ipca")
            selected = raw[-months:]
            start = selected[0]["date"]
            all_rolling = rolling_inflation(raw)
            chart = [{"date": p["date"], "ipca": p["value"]} for p in all_rolling if p["date"] >= start]
            daily_selic = observations(conn, "selic")
            daily_usd = observations(conn, "usd")
            for point in chart:
                month = point["date"][:7]
                for key, values in (("selic", daily_selic), ("usd", daily_usd)):
                    matches = [p for p in values if p["date"][:7] == month]
                    point[key] = matches[-1]["value"] if matches else None
            meta = [dict(r) for r in conn.execute("SELECT * FROM ingestion ORDER BY series")]
        last_ipca = all_rolling[-1]
        prev_ipca = all_rolling[-2]
        return jsonify(
            months=months, start=start, end=selected[-1]["date"], chart=chart,
            kpis={
                "ipca": {"value": last_ipca["value"], "delta": round(last_ipca["value"] - prev_ipca["value"], 2), "date": last_ipca["date"]},
                "selic": {"value": daily_selic[-1]["value"], "date": daily_selic[-1]["date"]},
                "usd": {"value": daily_usd[-1]["value"], "date": daily_usd[-1]["date"]},
                "purchasing": simulate(1000, [p["value"] for p in selected]),
            },
            observations=sum(m["count"] for m in meta), sources=meta,
            mode="historical_snapshot", monthly_ipca=selected,
        )

    @app.get("/api/series")
    def series():
        with db() as conn:
            result = []
            for key, item in CATALOG.items():
                summary = dict(conn.execute("SELECT COUNT(*) count, MIN(date) start, MAX(date) end FROM observations WHERE series=?", (key,)).fetchone())
                meta = dict(conn.execute("SELECT * FROM ingestion WHERE series=?", (key,)).fetchone())
                result.append({"id": key, **item, **summary, **meta})
        return jsonify(series=result)

    @app.get("/api/series/<key>")
    def series_detail(key):
        if key not in CATALOG:
            return jsonify(error="Série não encontrada."), 404
        start = request.args.get("start", "0001-01-01")
        end = request.args.get("end", "9999-12-31")
        date.fromisoformat(start)
        date.fromisoformat(end)
        if start > end:
            raise ValueError("Data inicial deve ser anterior à final.")
        with db() as conn:
            points = [p for p in observations(conn, key) if start <= p["date"] <= end]
        return jsonify(id=key, **CATALOG[key], count=len(points), points=points)

    @app.get("/api/export.csv")
    def export():
        months = period()
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["serie", "data", "valor", "unidade", "codigo_sgs", "fonte"])
        with db() as conn:
            cutoff = observations(conn, "ipca")[-months]["date"]
            for key, meta in CATALOG.items():
                for p in observations(conn, key):
                    if p["date"] >= cutoff:
                        writer.writerow([key, p["date"], p["value"], meta["unit"], meta["code"], f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{meta['code']}/dados"])
        return Response("\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="vertice-{months}m.csv"'})

    @app.post("/api/simulate")
    def simulation():
        if denied := reject_foreign_origin():
            return denied
        payload = request.get_json()
        if not isinstance(payload, dict):
            raise ValueError("Envie um objeto JSON.")
        amount = payload.get("amount")
        months = payload.get("months", 12)
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) or not 1 <= amount <= 100000000:
            raise ValueError("Valor deve estar entre R$ 1 e R$ 100 milhões.")
        if type(months) is not int or months not in (12, 24, 36):
            raise ValueError("Período deve ser 12, 24 ou 36 meses.")
        with db() as conn:
            points = observations(conn, "ipca")[-months:]
        return jsonify(**simulate(amount, [p["value"] for p in points]), start=points[0]["date"], end=points[-1]["date"], methodology="IPCA composto, sem remuneração nominal, impostos ou taxas. Experimento histórico; não é previsão.")

    @app.post("/api/investments/simulate")
    def investment_simulation():
        if denied := reject_foreign_origin():
            return denied
        return jsonify(project_investment(request.get_json()))

    @app.route("/api/investigations", methods=["GET", "POST"])
    def investigations():
        with db() as conn:
            if request.method == "POST":
                if denied := reject_foreign_origin():
                    return denied
                data = request.get_json()
                if not isinstance(data, dict):
                    raise ValueError("Envie um objeto JSON.")
                title, months = data.get("title"), data.get("months")
                if not isinstance(title, str) or not 3 <= len(title.strip()) <= 100 or type(months) is not int or months not in (12, 24, 36):
                    raise ValueError("Título deve ter 3 a 100 caracteres e período válido.")
                if conn.execute("SELECT COUNT(*) FROM investigations").fetchone()[0] >= 100:
                    return jsonify(error="Limite de 100 análises locais atingido."), 409
                cursor = conn.execute("INSERT INTO investigations (title,period) VALUES (?,?)", (title.strip(), months))
                return jsonify(id=cursor.lastrowid, title=title.strip(), period=months), 201
            return jsonify(investigations=[dict(row) for row in conn.execute("SELECT * FROM investigations ORDER BY id DESC")])

    @app.delete("/api/investigations/<int:investigation_id>")
    def delete_investigation(investigation_id):
        if denied := reject_foreign_origin():
            return denied
        with db() as conn:
            cursor = conn.execute("DELETE FROM investigations WHERE id=?", (investigation_id,))
            if cursor.rowcount == 0:
                return jsonify(error="Análise não encontrada."), 404
        return Response(status=204)

    return app
