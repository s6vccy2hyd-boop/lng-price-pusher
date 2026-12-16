"""重庆石油天然气交易中心 - 中国LNG厂站价格（公开免登录）。

页面：https://www.chinacqpgx.com/ycjg/index?area=&t1=&t2=&p=1
支持按省份 area=辽宁/吉林/黑龙江 过滤，含每日出厂报价与涨跌。
"""
from __future__ import annotations

import logging
import re
from urllib.parse import quote

from bs4 import BeautifulSoup

from ..http_client import HttpClient
from ..models import FetchResult, PriceRecord
from .base import guess_kind, norm_province, to_float

logger = logging.getLogger(__name__)

BASE = "https://www.chinacqpgx.com/ycjg/index"
LABEL = "重庆石油天然气交易中心"


def _parse_page(html: str, source: str = "chinacqpgx") -> list[PriceRecord]:
    soup = BeautifulSoup(html, "lxml")
    records: list[PriceRecord] = []
    for li in soup.select("div.price-list li[data-company]"):
        spans = li.find_all("span")
        if len(spans) < 5:
            continue
        date = spans[0].get_text(strip=True)
        province = norm_province(spans[1].get_text(strip=True) or li.get("data-area", ""))
        company = spans[2].get_text(strip=True) or li.get("data-company", "")
        price = to_float(spans[3].get_text(strip=True))
        change_txt = spans[4].get_text(strip=True)
        change = to_float(change_txt)
        if change_txt.startswith("上浮") and change is not None:
            pass  # 保持正值
        elif change_txt.startswith("下浮") and change is not None:
            change = -abs(change)
        note = change_txt if change_txt in ("持平",) else ""
        # 环比涨跌字段可能是"上浮50/下浮50/持平"
        if change_txt == "持平":
            change = 0.0
            note = "持平"
        prev = None
        if price is not None and change is not None:
            prev = price - change
        records.append(
            PriceRecord(
                source=source,
                source_label=LABEL,
                province=province,
                company=company,
                kind=guess_kind(company),
                date=date,
                price=price,
                prev_price=prev,
                change=change,
                note=note,
                raw=change_txt,
            )
        )
    return records


def fetch_chinacqpgx(client: HttpClient, provinces) -> FetchResult:
    all_records: list[PriceRecord] = []
    errors = []
    # 先抓不带省份的全国列表（含接收站），再按省份各抓一页历史
    urls = [f"{BASE}?area=&t1=&t2=&p=1", f"{BASE}?area=&t1=&t2=&p=2"]
    for p in provinces or []:
        urls.append(f"{BASE}?area={quote(p)}&t1=&t2=&p=1")

    for url in urls:
        resp = client.get(url)
        if resp is None or resp.status_code != 200:
            errors.append(f"{url} -> {resp.status_code if resp else 'ERR'}")
            continue
        try:
            all_records.extend(_parse_page(resp.text))
        except Exception as e:  # noqa: BLE001
            logger.exception("解析 chinacqpgx 失败 %s", url)
            errors.append(str(e))

    # 同一 (date, province, company, source) 去重，保留先出现的
    seen = set()
    uniq = []
    for r in all_records:
        key = (r.date, r.province, r.company, r.source)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)

    ok = len(uniq) > 0
    msg = f"共 {len(uniq)} 条" + (f"，异常: {errors}" if errors else "")
    return FetchResult(source="chinacqpgx", source_label=LABEL, ok=ok, records=uniq, message=msg)
