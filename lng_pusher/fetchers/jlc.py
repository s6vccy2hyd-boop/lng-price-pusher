"""金联创数据源。

1) jlc_index  — 公开：LNG东北价格指数（zhis.315i.com），含日/周/月表
2) jlc_quotes — 需登录：液厂挂牌价 / LNG接收站挂牌价（jiag.315i.com）
                页面有滑块验证，必须提供浏览器 Cookie（JLC_COOKIE）。
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from ..http_client import HttpClient, looks_blocked
from ..models import FetchResult, PriceRecord
from .base import guess_kind, norm_province, to_float

logger = logging.getLogger(__name__)

LABEL = "金联创"

INDEX_URL = (
    "http://zhis.315i.com/exponent/main/002"
    "?productClassId=002001&columnClassId=002001001&priceIndexClassId=002001001008"
)

YECHANG_URL = (
    "https://jiag.315i.com/price/main"
    "?productClassId=002001&columnClassId=002001003001&timeType=0&finalNotColumn=1"
)
JIESHOU_URL = (
    "https://jiag.315i.com/price/main"
    "?productClassId=002001&columnClassId=002001003002&timeType=0&finalNotColumn=1"
)


# ---------------- 公开指数 ----------------
def fetch_jlc_index(client: HttpClient, provinces) -> FetchResult:
    """抓 LNG东北价格指数日表（公开）。"""
    resp = client.get(INDEX_URL)
    if resp is None or resp.status_code != 200:
        return FetchResult("jlc_index", LABEL, False, [], f"HTTP {resp.status_code if resp else 'ERR'}")
    soup = BeautifulSoup(resp.text, "lxml")
    tables = soup.find_all("table")
    if not tables:
        return FetchResult("jlc_index", LABEL, False, [], "未找到指数表")

    records: list[PriceRecord] = []
    # 第一张表：日指数
    for tr in tables[0].find_all("tr")[1:]:
        cells = [c.get_text(strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) < 3:
            continue
        date_raw, value_raw, chg_raw = cells[0], cells[1], cells[2]
        pct = to_float(cells[3]) if len(cells) > 3 else None
        m = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", date_raw)
        if not m:
            continue
        date = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        price = to_float(value_raw)
        change = to_float(chg_raw)
        records.append(
            PriceRecord(
                source="jlc_index",
                source_label=LABEL,
                province="东北",
                company="LNG东北价格指数",
                kind="指数",
                date=date,
                price=price,
                change=change,
                change_pct=pct,
                note=chg_raw,
            )
        )

    ok = len(records) > 0
    return FetchResult("jlc_index", LABEL, ok, records, f"东北指数 {len(records)} 天")


# ---------------- 登录后：挂牌价 ----------------
def _parse_quote_table(html: str, kind: str) -> list[PriceRecord]:
    soup = BeautifulSoup(html, "lxml")
    records: list[PriceRecord] = []
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) < 3:
            continue
        # 常见列：产品 | 报价单位 | 地区 | 日期... | 单位  或 企业 | 地区 | 价格 | 日期
        joined = "|".join(cells)
        if any(k in joined for k in ("产品名称", "报价单位", "企业名称", "生产企业", "挂牌价", "价格", "元/吨")) or True:
            # 尝试识别含省份的行
            province = ""
            for cell in cells:
                p = norm_province(cell)
                if p in ("辽宁", "吉林", "黑龙江"):
                    province = p
                    break
            if not province:
                continue
            # 公司名：取第一个含"LNG/液化/燃气/能源/石油/昆仑/华润"或长度>4的中文字段
            company = ""
            price = None
            date = ""
            for cell in cells:
                if not company and re.search(r"[一-鿿]{3,}", cell) and cell not in ("液化天然气(LNG)", "液化天然气"):
                    if not re.fullmatch(r"[\d\-\./年月日]+", cell) and "元/吨" not in cell:
                        company = cell
                d = re.search(r"(\d{4}-\d{2}-\d{2})", cell)
                if d:
                    date = d.group(1)
                if price is None:
                    v = to_float(cell)
                    if v is not None and 1000 <= v <= 20000:
                        price = v
            if company and price is not None:
                records.append(
                    PriceRecord(
                        source="jlc_quotes",
                        source_label=LABEL,
                        province=province,
                        company=company,
                        kind=kind,
                        date=date,
                        price=price,
                    )
                )
    return records


def fetch_jlc_quotes(client: HttpClient, provinces, cookie: str = "", user: str = "", password: str = "") -> FetchResult:
    """抓金联创液厂/接收站挂牌价。无 Cookie 时跳过并说明原因。"""
    if not cookie:
        return FetchResult(
            "jlc_quotes",
            LABEL,
            False,
            [],
            "未配置 JLC_COOKIE（金联创明细页有滑块验证，需浏览器登录后复制 Cookie）",
        )

    client.set_cookie(cookie)
    records: list[PriceRecord] = []
    blocked_msgs = []

    for url, kind in ((YECHANG_URL, "液厂"), (JIESHOU_URL, "接收站")):
        resp = client.get(url)
        if resp is None:
            blocked_msgs.append(f"{kind}: 请求失败")
            continue
        html = resp.text
        if resp.status_code != 200 or looks_blocked(html):
            blocked_msgs.append(f"{kind}: 被拦截/需重新登录（HTTP {resp.status_code}）")
            continue
        try:
            got = _parse_quote_table(html, kind)
            records.extend(got)
            if not got:
                blocked_msgs.append(f"{kind}: 页面可访问但未解析出东北三省数据（页面结构可能变化）")
        except Exception as e:  # noqa: BLE001
            logger.exception("解析金联创挂牌价失败")
            blocked_msgs.append(f"{kind}: 解析错误 {e}")

    ok = len(records) > 0
    msg = f"共 {len(records)} 条" + ("；" + "；".join(blocked_msgs) if blocked_msgs else "")
    return FetchResult("jlc_quotes", LABEL, ok, records, msg)
