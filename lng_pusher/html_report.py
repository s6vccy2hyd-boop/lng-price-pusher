"""生成静态 HTML 价格看板（可发布到 GitHub Pages，手机可随时打开）。"""
from __future__ import annotations

from datetime import datetime
from html import escape

from .models import FetchResult, PriceRecord
from .report import PROV_ORDER, group_by_province, _change_cell, _sort_key


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1f2329;--muted:#6b7280;--up:#c0392b;--down:#1e8e3e;--line:#e5e7eb;--accent:#2563eb}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text);line-height:1.55}
.wrap{max-width:960px;margin:0 auto;padding:20px 16px 48px}
header{margin-bottom:18px}
h1{font-size:22px;margin:0 0 6px}
.sub{color:var(--muted);font-size:13px}
.badges{margin:10px 0 0;display:flex;flex-wrap:wrap;gap:8px}
.badge{font-size:12px;padding:3px 10px;border-radius:999px;background:#eef2ff;color:#3730a3}
.badge.warn{background:#fef3c7;color:#92400e}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 14px 6px;margin:14px 0;box-shadow:0 1px 2px rgba(16,24,40,.04)}
h2{font-size:16px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 6px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--muted);font-weight:600;font-size:12px}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.up{color:var(--up);font-weight:600}
.down{color:var(--down);font-weight:600}
.flat{color:var(--muted)}
.note{color:var(--muted);font-size:12px}
footer{color:var(--muted);font-size:12px;margin-top:22px}
.hl{background:#fffbeb}
"""


def build_html(
    records: list[PriceRecord],
    results: list[FetchResult],
    title: str = "东北 LNG 价格日报",
    date_str: str = "",
) -> str:
    date_str = date_str or datetime.now().strftime("%Y-%m-%d %H:%M")
    parts: list[str] = []
    parts.append("<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">")
    parts.append(
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    )
    parts.append(f"<title>{escape(title)}</title><style>{CSS}</style></head><body><div class=\"wrap\">")
    parts.append(f"<header><h1>{escape(title)}</h1>")
    parts.append(f"<div class=\"sub\">更新时间：{escape(date_str)} ｜ 地区：辽宁 · 吉林 · 黑龙江</div>")
    parts.append("<div class=\"badges\">")
    for res in results:
        cls = "badge" if res.ok else "badge warn"
        mark = "✓" if res.ok else "!"
        parts.append(f"<span class=\"{cls}\">{escape(res.source_label)} {mark}</span>")
    parts.append("</div></header>")

    # 指数
    idx = [r for r in records if r.kind == "指数"]
    if idx:
        parts.append("<div class=\"card\"><h2>📈 金联创 LNG 东北价格指数</h2><table>")
        parts.append("<tr><th>日期</th><th class=\"num\">指数</th><th class=\"num\">涨跌</th><th class=\"num\">幅度</th></tr>")
        for r in sorted(idx, key=lambda x: x.date, reverse=True)[:7]:
            cls = _chg_class(r)
            pct = f"{r.change_pct:+.2f}%" if r.change_pct is not None else "-"
            parts.append(
                f"<tr><td>{escape(r.date)}</td><td class=\"num\">{escape(r.display_price)}</td>"
                f"<td class=\"num {cls}\">{escape(_change_cell(r))}</td><td class=\"num\">{escape(pct)}</td></tr>"
            )
        parts.append("</table></div>")

    grouped = group_by_province(records)
    for prov in PROV_ORDER:
        rows = [r for r in (grouped.get(prov) or []) if r.kind != "指数"]
        parts.append(f"<div class=\"card\"><h2>🏭 {escape(prov)}</h2>")
        if not rows:
            parts.append("<p class=\"note\">暂无该省数据（当日停机/未报价，或需登录数据源）。</p></div>")
            continue
        rows.sort(key=_sort_key)
        parts.append("<table><tr><th>名称</th><th>类型</th><th class=\"num\">价格</th><th class=\"num\">较前日</th><th>备注</th><th>来源</th></tr>")
        for r in rows:
            cls = _chg_class(r)
            hl = " class=\"hl\"" if r.change and abs(r.change) >= 100 else ""
            parts.append(
                f"<tr{hl}><td>{escape(r.company)}</td><td>{escape(r.kind)}</td>"
                f"<td class=\"num\">{escape(r.display_price)}</td>"
                f"<td class=\"num {cls}\">{escape(_change_cell(r))}</td>"
                f"<td class=\"note\">{escape(r.note or '—')}</td>"
                f"<td class=\"note\">{escape(r.source_label)}</td></tr>"
            )
        parts.append("</table></div>")

    parts.append(
        "<footer>数据来源：金联创、隆众资讯、重庆石油天然气交易中心。本页由 GitHub Actions 每日自动更新，仅供参考。</footer>"
    )
    parts.append("</div></body></html>")
    return "".join(parts)


def _chg_class(r: PriceRecord) -> str:
    if r.change is None or r.change == 0:
        return "flat"
    return "up" if r.change > 0 else "down"
