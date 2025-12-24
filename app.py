from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from flask import Flask, jsonify, request, send_from_directory

from model_data import load_assets_from_json, run_optimization


BASE_DIR = Path(__file__).resolve().parent
ASSETS_JSON = BASE_DIR / "assets.json"
STATIC_DIR = BASE_DIR / "static"


app = Flask(__name__, static_folder=str(STATIC_DIR))


@app.get("/")
def home():
    # Statik HTML (Jinja yok)
    return (BASE_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/static/<path:filename>")
def static_files(filename: str):
    return send_from_directory(str(STATIC_DIR), filename)


@app.get("/api/assets")
def api_assets():
    if not ASSETS_JSON.exists():
        return jsonify({"items": [], "error": "assets.json bulunamadı. Önce export_assets.py çalıştır."}), 400
    data = json.loads(ASSETS_JSON.read_text(encoding="utf-8"))
    # Bazı durumlarda {items:[...]} formu gelebilir
    if isinstance(data, dict) and "items" in data:
        data = data["items"]
    return jsonify({"items": data})


@app.post("/api/optimize_batch")
def api_optimize_batch():
    """10 senaryo (bütçe x adet) için toplu optimizasyon."""

    payload = request.get_json(silent=True) or {}
    budgets = payload.get("budgets") or [60, 70, 80, 90, 100]
    counts = payload.get("counts") or [10, 20]

    # Güvenli tip dönüşümleri
    def _safe_int(x: Any, default: int) -> int:
        try:
            return int(float(x))
        except Exception:
            return default

    budgets_i = [_safe_int(b, 60) for b in budgets]
    counts_i = [_safe_int(c, 10) for c in counts]

    assets = load_assets_from_json(ASSETS_JSON)

    scenarios: List[Dict[str, Any]] = []
    for b in budgets_i:
        for k in counts_i:
            res = run_optimization(assets, budget=float(b), max_count=int(k))
            # UI kontratı: etiketi + seçilenler + özet
            scenarios.append(
                {
                    "label": f"Bütçe {b} – {k} Varlık",
                    "budget": b,
                    "max_count": k,
                    "summary": res.get("summary", {}),
                    "selected": res.get("selected", []),
                }
            )

    return jsonify({"ok": True, "scenarios": scenarios})


if __name__ == "__main__":
    app.run(debug=True)
