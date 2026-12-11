"""SQLite persistence and deterministic snapshot ingestion."""
import hashlib
import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = {
    "ipca": {"code": 433, "name": "IPCA", "unit": "% a.m.", "frequency": "Mensal", "producer": "IBGE / Banco Central", "description": "Índice Nacional de Preços ao Consumidor Amplo: variação mensal."},
    "selic": {"code": 432, "name": "Meta Selic", "unit": "% a.a.", "frequency": "Diária", "producer": "Banco Central", "description": "Meta da taxa básica de juros definida pelo Copom. Não é retorno de investimento."},
    "usd": {"code": 1, "name": "Dólar comercial", "unit": "R$ / US$", "frequency": "Dias úteis", "producer": "Banco Central", "description": "Taxa de câmbio livre, dólar americano, venda. Não é cotação de turismo."},
}


@contextmanager
def connect(path):
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def validate_rows(raw, key):
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"Série {key} vazia ou inválida.")
    points, seen = [], set()
    for row in raw:
        day = datetime.strptime(row["data"], "%d/%m/%Y").date().isoformat()
        value = float(row["valor"].replace(",", "."))
        if not math.isfinite(value) or day in seen:
            raise ValueError(f"Valor não finito ou data duplicada: {key} / {day}.")
        if key == "ipca" and value <= -100:
            raise ValueError("IPCA incompatível com composição.")
        if key in {"usd", "selic"} and value <= 0:
            raise ValueError("Cotação ou meta inválida.")
        seen.add(day)
        points.append({"date": day, "value": value})
    points.sort(key=lambda p: p["date"])
    if key == "ipca":
        for previous, current in zip(points, points[1:]):
            a, b = date.fromisoformat(previous["date"]), date.fromisoformat(current["date"])
            if b.year * 12 + b.month - (a.year * 12 + a.month) != 1:
                raise ValueError("IPCA contém lacuna mensal.")
    return points


def initialize(path, snapshots=None):
    snapshots = Path(snapshots or ROOT / "data" / "snapshots")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        conn.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS observations (
                series TEXT NOT NULL, date TEXT NOT NULL, value REAL NOT NULL,
                PRIMARY KEY (series, date)
            );
            CREATE TABLE IF NOT EXISTS ingestion (
                series TEXT PRIMARY KEY, source_url TEXT NOT NULL,
                fetched_at TEXT NOT NULL, sha256 TEXT NOT NULL, count INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS investigations (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                period INTEGER NOT NULL CHECK(period IN (12,24,36)),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
            );
        """)
        manifest = json.loads((snapshots / "manifest.json").read_text(encoding="utf-8-sig"))
        # Validate all sources before changing any observation. One transaction per snapshot set.
        batches = []
        for key in CATALOG:
            payload = (snapshots / f"{key}.json").read_bytes()
            meta = manifest["series"][key]
            digest = hashlib.sha256(payload).hexdigest()
            if digest != meta["sha256"]:
                raise ValueError(f"Integridade do snapshot {key} não confere.")
            points = validate_rows(json.loads(payload.decode("utf-8-sig")), key)
            if len(points) != meta["count"]:
                raise ValueError("Contagem divergente no manifesto.")
            batches.append((key, meta, digest, points))
        for key, meta, digest, points in batches:
            current = conn.execute("SELECT sha256 FROM ingestion WHERE series=?", (key,)).fetchone()
            if current and current["sha256"] == digest:
                continue
            conn.execute("DELETE FROM observations WHERE series=?", (key,))
            conn.executemany("INSERT INTO observations VALUES (?,?,?)", [(key, p["date"], p["value"]) for p in points])
            conn.execute("INSERT OR REPLACE INTO ingestion VALUES (?,?,?,?,?)", (key, meta["source_url"], meta["fetched_at"], digest, len(points)))


def observations(conn, key):
    return [dict(row) for row in conn.execute("SELECT date,value FROM observations WHERE series=? ORDER BY date", (key,))]
