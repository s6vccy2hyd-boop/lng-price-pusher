"""抓取器公共工具。"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from ..models import PriceRecord

PROVINCES = ("辽宁", "吉林", "黑龙江")


def norm_province(text: str) -> str:
    if not text:
        return ""
    t = text.replace("省", "").replace("市", "").strip()
    for p in PROVINCES:
        if p in t:
            return p
    return t


def to_float(s) -> Optional[float]:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip().replace(",", "").replace("，", "")
    if not t or t in {"-", "--", "/", "—", "持平"}:
        return None
    t = t.replace("元/吨", "").replace("元", "")
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m.group()) if m else None


def guess_kind(company: str) -> str:
    name = company or ""
    if any(k in name for k in ("接收站", "LNG接收", "如东", "大鹏", "九丰", "中海油", "中石油大连", "唐山LNG", "天津LNG", "启东", "滨海", "迭福", "粤东", "北海", "洋山", "五号沟", "宁波")):
        return "接收站"
    return "液厂"


def filter_provinces(records: Iterable[PriceRecord], provinces) -> list[PriceRecord]:
    prov_set = set(provinces or PROVINCES)
    out = []
    for r in records:
        if r.province in prov_set or r.province in ("东北", ""):
            out.append(r)
    return out
