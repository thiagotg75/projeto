"""Fetch official SGS observations. Run manually; never during HTTP requests."""
import argparse
import hashlib
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vertice.db import CATALOG, validate_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", default="2025-12-31", help="ISO end date; default is the reproducible portfolio window")
    args = parser.parse_args()
    end = date.fromisoformat(args.end)
    if end < date(2025, 12, 31) or end > date.today():
        parser.error("End date must be between 2025-12-31 and today.")
    folder = ROOT / "data" / "snapshots"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "mode": "historical_snapshot", "series": {}}
    payloads = {}
    for key, meta in CATALOG.items():
        url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{meta['code']}/dados?" + urlencode({"formato": "json", "dataInicial": "01/01/2022", "dataFinal": end.strftime("%d/%m/%Y")})
        for attempt in range(3):
            try:
                with urlopen(Request(url, headers={"User-Agent": "Vertice-Portfolio/1.0"}), timeout=45) as response:
                    payload = response.read()
                points = validate_rows(json.loads(payload.decode("utf-8-sig")), key)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(attempt + 1)
        if len(points) < (48 if key == "ipca" else 900):
            raise ValueError(f"Unexpected short dataset: {key}")
        payloads[key] = payload
        manifest["series"][key] = {
            "code": meta["code"], "source_url": url,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "sha256": hashlib.sha256(payload).hexdigest(), "count": len(points),
            "start": points[0]["date"], "end": points[-1]["date"],
        }
        print(f"{key}: {len(points)} validated observations, through {points[-1]['date']}")
    # All responses validated before publishing the new set. Do not run concurrently with startup.
    for key, payload in payloads.items():
        (folder / f"{key}.json").write_bytes(payload)
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Snapshot written. Restart the app to ingest it in one SQLite transaction.")


if __name__ == "__main__":
    main()
