#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""model_data.py

- assets.json'dan güvenli veri okuma
- AHP tek skor (min-max normalize + sabit ağırlıklar)
- Bütçe + adet kısıtlı 0/1 knapsack (DP)

NOT:
- 'kritik' optimizasyon hesabına dahil edilmez; sadece çıktı alanıdır.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# AHP ağırlıkları (sabit)
W_SAIDI = 0.25
W_SAIFI = 0.25
W_COST = 0.10
W_HI = 0.40


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if x is None:
            return default
        if isinstance(x, str):
            x = x.strip().replace(",", ".")
        return float(x)
    except Exception:
        return default


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        if x is None:
            return default
        if isinstance(x, str):
            x = x.strip()
        return int(float(x))
    except Exception:
        return default


def _normalize_minmax(values: List[float], invert: bool = False) -> List[float]:
    if not values:
        return []
    vmin = min(values)
    vmax = max(values)
    if vmax == vmin:
        out = [0.0 for _ in values]
    else:
        out = [(v - vmin) / (vmax - vmin) for v in values]
    if invert:
        out = [1.0 - z for z in out]
    return out


def load_assets_from_json(path: Path) -> List[Dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "items" in raw:
        raw = raw["items"]
    if not isinstance(raw, list):
        return []

    assets: List[Dict[str, Any]] = []
    for i, a in enumerate(raw, start=1):
        if not isinstance(a, dict):
            continue
        assets.append(
            {
                "id": _safe_int(a.get("id", i), i),
                "sebeke_unsuru": a.get("sebeke_unsuru")
                or a.get("sebek_unsuru")
                or a.get("Şebeke Unsuru")
                or "",
                "karar": a.get("karar") or a.get("operasyon") or a.get("Yatırım") or "",
                "grup": a.get("grup") or a.get("Gruplar") or "",
                "saidi": _safe_float(a.get("saidi"), 0.0),
                "saifi": _safe_float(a.get("saifi"), 0.0),
                "maliyet": _safe_float(a.get("maliyet"), 0.0),
                "hi": _safe_float(a.get("hi"), 0.0),
                "kritik": bool(a.get("kritik")) if isinstance(a.get("kritik"), bool) else bool(_safe_int(a.get("kritik"), 0)),
            }
        )
    return assets


def compute_ahp_scores(assets: List[Dict[str, Any]]) -> List[float]:
    saidi = [_safe_float(a.get("saidi")) for a in assets]
    saifi = [_safe_float(a.get("saifi")) for a in assets]
    cost = [_safe_float(a.get("maliyet")) for a in assets]
    hi = [_safe_float(a.get("hi")) for a in assets]

    # SAIDI/SAIFI düşük daha iyi
    n_saidi = _normalize_minmax(saidi, invert=True)
    n_saifi = _normalize_minmax(saifi, invert=True)
    # maliyet düşük daha iyi
    n_cost = _normalize_minmax(cost, invert=True)
    # HI yüksek daha iyi
    n_hi = _normalize_minmax(hi, invert=False)

    scores: List[float] = []
    for i in range(len(assets)):
        s = W_SAIDI * n_saidi[i] + W_SAIFI * n_saifi[i] + W_COST * n_cost[i] + W_HI * n_hi[i]
        scores.append(float(s))
    return scores


def run_optimization(assets: List[Dict[str, Any]], budget: float, max_count: int) -> Dict[str, Any]:
    """0/1 knapsack + adet kısıtı (DP)

    Amaç: toplam AHP skorunu maksimize et
    Kısıtlar: toplam maliyet <= budget, seçilen sayısı <= max_count
    """

    if not assets:
        return {"ok": False, "selected": [], "summary": {"selected_count": 0, "objective": 0.0}}

    B = max(0, int(round(_safe_float(budget, 0.0))))
    K = max(0, int(max_count))

    if B == 0 or K == 0:
        return {
            "ok": True,
            "selected": [],
            "summary": {
                "budget": float(budget),
                "budget_used": 0.0,
                "budget_left": float(budget),
                "max_count": K,
                "selected_count": 0,
                "objective": 0.0,
            },
        }

    scores = compute_ahp_scores(assets)
    costs = [max(0, int(round(_safe_float(a.get("maliyet"), 0.0)))) for a in assets]
    n = len(assets)

    # dp[k][b] = en iyi skor
    dp = [[-1e18] * (B + 1) for _ in range(K + 1)]
    parent: List[List[Optional[Tuple[int, int]]]] = [[None] * (B + 1) for _ in range(K + 1)]
    dp[0][0] = 0.0

    for idx in range(n):
        c = costs[idx]
        v = scores[idx]
        if c <= 0:
            continue
        for k in range(K - 1, -1, -1):
            for b in range(B - c, -1, -1):
                if dp[k][b] <= -1e17:
                    continue
                nb = b + c
                nv = dp[k][b] + v
                if nv > dp[k + 1][nb]:
                    dp[k + 1][nb] = nv
                    parent[k + 1][nb] = (b, idx)

    # en iyi çözüm
    best_val = -1e18
    best_k, best_b = 0, 0
    for k in range(K + 1):
        for b in range(B + 1):
            if dp[k][b] > best_val:
                best_val = dp[k][b]
                best_k, best_b = k, b

    selected_idx: List[int] = []
    k, b = best_k, best_b
    while k > 0 and parent[k][b] is not None:
        pb, idx = parent[k][b]
        selected_idx.append(idx)
        b = pb
        k -= 1
    selected_idx.reverse()

    selected: List[Dict[str, Any]] = []
    budget_used = 0.0
    for idx in selected_idx:
        a = dict(assets[idx])
        a["ahp_skor"] = round(scores[idx], 6)
        selected.append(a)
        budget_used += _safe_float(a.get("maliyet"), 0.0)

    selected.sort(key=lambda x: x.get("ahp_skor", 0.0), reverse=True)

    return {
        "ok": True,
        "selected": selected,
        "summary": {
            "budget": float(budget),
            "budget_used": round(budget_used, 3),
            "budget_left": round(float(budget) - budget_used, 3),
            "max_count": K,
            "selected_count": len(selected),
            "objective": round(float(best_val), 6) if best_val > -1e17 else 0.0,
        },
    }
