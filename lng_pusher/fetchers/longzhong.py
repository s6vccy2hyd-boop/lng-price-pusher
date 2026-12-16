"""隆众资讯《东北LNG工厂价格汇总表》抓取。

数据实际发布在「我的钢铁网」能源化工频道：
  https://nenghua.mysteel.com/a/{id}/{hash}.html
公开预览只给黑龙江全量 + 吉林开头（正文以“…”截断）；
提供 MS_COOKIE 后可读全文。文章直链需通过搜索引擎发现，
也可用环境变量 LONGZHONG_ARTICLE_URL 直接指定。

正文表格被拍平成纯文本，形如：
  省份品种名称生产企业价格上一工作日价格涨跌值中文备注计价单位
  黑龙江省LNG中晟国金-暂不报价元/吨
  黑龙江省LNG交投壮龙655065500元/吨
  …
"""
from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import quote, unquote, urlparse, parse_qs

from bs4 import BeautifulSoup

from ..http_client import HttpClient, looks_blocked
from ..models import FetchResult, PriceRecord
from .base import guess_kind, norm_province, to_float

logger = logging.getLogger(__name__)

LABEL = "隆众资讯"
SEARCH_KEYWORD = "东北LNG工厂价格汇总表"

# 数字粘连解析：价格(4位) + 昨价(4位) + 涨跌(可负)
NUM_RE = re.compile(r"^(\d{4})(\d{3,5})(-?\d{1,5})$")
SEG_RE = re.compile(
    r"(?P<prov>黑龙江|吉林|辽宁)省?LNG(?P<body>.+?)(?=(?:黑龙江|吉林|辽宁)省?LNG|资讯编辑|$)"
)
BING_U_RE = re.compile(r"^https?://www\.bing\.com/ck/a\?[^#]*?[?&]u=a1([^&]+)")


def _decode_bing_url(href: str) -> Optional[str]:
    """解析 Bing 跳转链接里的真实 URL（base64）。"""
    if "nenghua.mysteel.com" in href and "/a/" in href and "bing.com" not in href:
        return href
    m = BING_U_RE.search(href)
    if not m:
        return None
    import base64

    raw = m.group(1)
    pad = "=" * (-len(raw) % 4)
    try:
        decoded = base64.urlsafe_b64decode(raw + pad).decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001
        return None
    return decoded if "nenghua.mysteel.com" in decoded else None


def discover_article_url(client: HttpClient, extra_url: str = "") -> Optional[str]:
    """按优先级找到当日（或最新）汇总表文章链接。"""
    if extra_url:
        return extra_url

    candidates = []
    queries = [
        f"{SEARCH_KEYWORD} site:nenghua.mysteel.com",
        f"{SEARCH_KEYWORD} 隆众",
        f"2026 {SEARCH_KEYWORD}",
    ]
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }

    # 1) Bing
    for q in queries:
        url = f"https://www.bing.com/search?q={quote(q)}&setlang=zh-CN"
        resp = client.get(url, headers=headers)
        if not resp or resp.status_code != 200:
            continue
        soup = BeautifulSoup(resp.text, "lxml")
        for a in soup.find_all("a", href=True):
            real = _decode_bing_url(a["href"]) or (
                a["href"] if "nenghua.mysteel.com/a/" in a["href"] else None
            )
            if real and "/a/" in real:
                candidates.append(real.split("&")[0])
        if candidates:
            break

    # 2) 百度兜底
    if not candidates:
        url = f"https://www.baidu.com/s?wd={quote(SEARCH_KEYWORD + ' nenghua.mysteel.com')}"
        resp = client.get(url, headers=headers)
        if resp and resp.status_code == 200:
            for m in re.finditer(r"https?://nenghua\.mysteel\.com/a/\d+/[A-Za-z0-9]+\.html", resp.text):
                candidates.append(m.group(0))

    # 去重并返回第一个
    seen = set()
    for u in candidates:
        if u not in seen:
            seen.add(u)
            logger.info("发现隆众文章: %s", u)
            return u
    return None


def parse_longzhong_text(text: str) -> list[PriceRecord]:
    """解析拍平后的东北LNG工厂价格表文本。"""
    text = re.sub(r"\s+", "", text or "")
    # 去掉表头噪音
    text = text.replace("省份品种名称生产企业价格上一工作日价格涨跌值中文备注计价单位", "")

    records: list[PriceRecord] = []
    for m in SEG_RE.finditer(text):
        prov = norm_province(m.group("prov"))
        body = m.group("body").strip()
        # body 形如：中晟国金-暂不报价元/吨   或   交投壮龙655065500元/吨
        for piece in body.split("元/吨"):
            piece = piece.strip()
            if not piece:
                continue
            rec = _parse_segment(prov, piece)
            if rec:
                records.append(rec)
    return records


def _parse_segment(prov: str, piece: str) -> Optional[PriceRecord]:
    # 无价格：名字-备注
    m = re.match(r"^([一-鿿A-Za-z0-9（）()·\-]+)-([一-鿿]{2,10})$", piece)
    if m:
        return PriceRecord(
            source="longzhong",
            source_label=LABEL,
            province=prov,
            company=m.group(1).strip(),
            kind="液厂",
            date="",
            price=None,
            note=m.group(2).strip(),
        )
    # 有价格：名字 + 粘连数字
    m = re.match(r"^([一-鿿A-Za-z0-9（）()·\-]+?)(\d{9,12})$", piece)
    if m:
        name, digits = m.group(1), m.group(2)
        nm = NUM_RE.match(digits)
        if nm:
            price, prev, chg = float(nm.group(1)), float(nm.group(2)), float(nm.group(3))
            return PriceRecord(
                source="longzhong",
                source_label=LABEL,
                province=prov,
                company=name.strip(),
                kind="液厂",
                date="",
                price=price,
                prev_price=prev,
                change=chg,
                note="",
            )
        # 退化：按前4位当价格
        price = float(digits[:4])
        return PriceRecord(
            source="longzhong",
            source_label=LABEL,
            province=prov,
            company=name.strip(),
            kind="液厂",
            date="",
            price=price,
        )
    # 名字里已带 LNG 等
    if re.search(r"[一-鿿]{2,}", piece):
        return PriceRecord(
            source="longzhong",
            source_label=LABEL,
            province=prov,
            company=piece[:24],
            kind="液厂",
            date="",
            price=to_float(piece),
            note="",
        )
    return None


def fetch_longzhong(
    client: HttpClient,
    provinces,
    cookie: str = "",
    article_url: str = "",
) -> FetchResult:
    url = discover_article_url(client, article_url)
    if not url:
        return FetchResult(
            "longzhong",
            LABEL,
            False,
            [],
            "未能自动找到当日《东北LNG工厂价格汇总表》文章链接。"
            "可设置环境变量 LONGZHONG_ARTICLE_URL 指定直链，或稍后重试。",
        )

    if cookie:
        client.set_cookie(cookie)

    resp = client.get(url)
    if resp is None:
        return FetchResult("longzhong", LABEL, False, [], f"请求失败 {url}")
    if resp.status_code != 200:
        return FetchResult("longzhong", LABEL, False, [], f"HTTP {resp.status_code} {url}")

    soup = BeautifulSoup(resp.text, "lxml")
    # 标题与日期
    title = soup.title.get_text(strip=True) if soup.title else ""
    body_el = soup.select_one("div.content-text") or soup.select_one("#article-content")
    body_text = body_el.get_text(" ", strip=True) if body_el else soup.get_text(" ", strip=True)

    date = ""
    m = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", title + " " + body_text[:200])
    if m:
        date = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    records = parse_longzhong_text(body_text)
    for r in records:
        if not r.date:
            r.date = date

    truncated = "…" in (body_el.get_text() if body_el else "")
    if truncated and not cookie:
        msg = (
            f"公开预览已解析 {len(records)} 条（黑龙江较全，吉林/辽宁可能不全）。"
            f"完整明细需配置 MS_COOKIE。文章: {url}"
        )
    elif truncated:
        msg = f"解析 {len(records)} 条，正文仍有截断标记，请确认 Cookie 是否有效。文章: {url}"
    else:
        msg = f"解析 {len(records)} 条。文章: {url}"

    # 只保留关注省份
    want = set(provinces or [])
    records = [r for r in records if r.province in want] if want else records

    return FetchResult("longzhong", LABEL, len(records) > 0, records, msg)
