"""Local entry point; optional workspace-local dependencies are supported."""
import os
import sys
from pathlib import Path

vendor = Path(__file__).resolve().parent / ".vendor"
if vendor.is_dir():
    sys.path.insert(0, str(vendor))

from vertice.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=False)
