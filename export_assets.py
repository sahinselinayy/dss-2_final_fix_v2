#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""export_assets.py

Excel (2550veri.xlsx) -> assets.json

Beklenen alanlar (assets.json):
  - id
  - sebeke_unsuru
  - karar (Bakım/Yatırım)
  - grup
  - saidi
  - saifi
  - maliyet
  - hi
  - kritik (bool)

Notlar:
  * Excel kolon isimleri Türkçe ve farklı yazımlarda olabilir.
  * Script olabildiğince esnek eşleme yapar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd


EXCEL_PATH = Path("2550veri.xlsx")
OUTPUT_JSON = Path("assets.json")


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(x):
            return default
        if isinstance(x, str):
            x = x.strip().replace(",", ".")
        return float(x)
    except Exception:
        return default


def _truthy(x: Any) -> bool:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return False
    if isinstance(x, bool):
        return x
    if isinstance(x, (int, float)):
        return float(x) != 0
    s = str(x).strip().lower()
    return s in {"1", "true", "evet", "kritik", "k", "yes", "var"}


def _get(row: pd.Series, *keys: str) -> Optional[Any]:
    for k in keys:
        if k in row.index:
            return row.get(k)
    return None


def main() -> None:
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Excel bulunamadı: {EXCEL_PATH}")

    df = pd.read_excel(EXCEL_PATH)
    print(f"Excel shape: {df.shape}")
    print("Excel kolonları:", list(df.columns))

    assets = []
    for i, (_, row) in enumerate(df.iterrows(), start=1):
        sebeke_unsuru = _get(row, "Şebeke Unsuru", "Sebeke Unsuru", "sebek_unsuru", "sebeke_unsuru")
        grup = _get(row, "Gruplar", "Grup", "GRUP", "grup")

        # SAIDI/SAIFI Excel'de genellikle SAİDİ/SAİFİ (noktalı İ) geçiyor
        saidi = _safe_float(_get(row, "SAİDİ", "SAIDI", "Saidi", "saidi"), 0.0)
        saifi = _safe_float(_get(row, "SAİFİ", "SAIFI", "Saifi", "saifi"), 0.0)

        maliyet = _safe_float(_get(row, "Maliyet", "MALIYET", "maliyet", "Cost"), 0.0)
        hi = _safe_float(_get(row, "HI", "Hi", "hi"), 0.0)

        # Karar: 'Yatırım' kolonu çoğunlukla 1/0 veya metin olabilir
        yatirim_flag = _truthy(_get(row, "Yatırım", "Yatirim", "YATIRIM", "yatirim"))
        karar = "Yatırım" if yatirim_flag else "Bakım"

        kritik = _truthy(_get(row, "Kritik Yerler", "Kritik", "kritik", "Kategori"))

        assets.append(
            {
                "id": i,
                "sebeke_unsuru": str(sebeke_unsuru).strip() if sebeke_unsuru is not None else "",
                "karar": karar,
                "grup": str(grup).strip() if grup is not None else "",
                "saidi": saidi,
                "saifi": saifi,
                "maliyet": maliyet,
                "hi": hi,
                "kritik": bool(kritik),
            }
        )

    OUTPUT_JSON.write_text(json.dumps(assets, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"assets.json üretildi → {len(assets)} kayıt")


if __name__ == "__main__":
    main()
