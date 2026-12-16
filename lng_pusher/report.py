"""聚合与报告生成（微信 Markdown 文案）。"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any, Iterable

from .models import FetchResult, PriceRecord

PROV_ORDER = ["辽宁", "吉林", "黑龙江"]
KIND_ORDER = ["接收站", "液厂", "指数"]


def merge_records(results: Iterable[FetchResult], provinces) -> list[PriceRecord]:
    """合并多源；同企业只保留最新日期，指数保留近若干日。"""
    want = set(provinces or [])
    pool: list[PriceRecord] = []
    for res in results:
        for r in res.records:
            if want and r.province not in want and r.province != "东北":
                continue
            pool.append(r)

    # 指数：全部保留（按日期倒序，后面截取展示）
    idxs = [r for r in pool if r.kind == "指数"]
    idxs.sort(key=lambda x: x.date, reverse=True)

    # 企业价：按 (省份, 名称, 来源) 取日期最新一条
    firms: dict[tuple, PriceRecord] = {}
    for r in pool:
        if r.kind == "指数":
            continue
        key = (r.province, r.company, r.source)
        cur = firms.get(key)
        if cur is None or (r.date or "") >= (cur.date or ""):
            firms[key] = r

    out = list(firms.values()) + idxs
    return out


def group_by_province(records: list[PriceRecord]) -> dict[str, list[PriceRecord]]:
    grouped: dict[str, list[PriceRecord]] = defaultdict(list)
    for r in records:
        grouped[r.province].append(r)
    return grouped


def _sort_key(r: PriceRecord):
    kind_rank = KIND_ORDER.index(r.kind) if r.kind in KIND_ORDER else 9
    return (PROV_ORDER.index(r.province) if r.province in PROV_ORDER else 9, kind_rank, r.company)


def _change_cell(r: PriceRecord) -> str:
    if r.change is None:
        return r.note or "-"
    arrow = "↑" if r.change > 0 else ("↓" if r.change < 0 else "→")
    sign = "+" if r.change > 0 else ""
    pct = f" {r.change_pct:+.2f}%" if r.change_pct not in (None, 0) else ""
    return f"{arrow} {sign}{r.change:.0f}{pct}"


def build_markdown(
    records: list[PriceRecord],
    results: list[FetchResult],
    title: str = "东北 LNG 价格日报",
    date_str: str = "",
) -> str:
    date_str = date_str or datetime.now().strftime("%Y-%m-%d")
    lines: list[str] = []
    lines.append(f"# {title}")
    lines.append(f"**{date_str}** · 关注：辽宁 / 吉林 / 黑龙江")
    lines.append("")

    # 数据源状态
    lines.append("## 📡 数据源状态")
    for res in results:
        flag = "✅" if res.ok else "⚠️"
        lines.append(f"- {flag} **{res.source_label}**：{res.message or ('成功 %d 条' % len(res.records))}")
    lines.append("")

    if not records:
        lines.append("> 今日未取到价格数据，请检查数据源配置或 Cookie。")
        return "\n".join(lines)

    # 区域指数
    idx = [r for r in records if r.kind == "指数"]
    if idx:
        lines.append("## 📈 金联创 LNG 东北价格指数")
        lines.append("")
        lines.append("| 日期 | 指数 | 涨跌 | 幅度 |")
        lines.append("|---|---:|---:|---:|")
        for r in sorted(idx, key=lambda x: x.date, reverse=True)[:5]:
            pct = f"{r.change_pct:+.2f}%" if r.change_pct is not None else "-"
            lines.append(f"| {r.date} | {r.display_price} | {_change_cell(r)} | {pct} |")
        lines.append("")

    grouped = group_by_province(records)
    # 按省输出
    for prov in PROV_ORDER:
        rows = grouped.get(prov) or []
        # 本省指数/区域行跳过（上面已展示）
        rows = [r for r in rows if r.kind != "指数"]
        if not rows:
            lines.append(f"## 🏭 {prov}")
            lines.append("")
            lines.append("> 暂无该省数据（可能当日停机/未报价，或需登录数据源）。")
            lines.append("")
            continue
        rows.sort(key=_sort_key)
        lines.append(f"## 🏭 {prov}")
        lines.append("")
        lines.append("| 名称 | 类型 | 价格 | 较前日 | 备注 | 来源 |")
        lines.append("|---|---|---:|---:|---|---|")
        for r in rows:
            lines.append(
                f"| {r.company} | {r.kind} | {r.display_price} | {_change_cell(r)} | {r.note or '—'} | {r.source_label} |"
            )
        lines.append("")

    # 简要摘要
    priced = [r for r in records if r.price is not None and r.kind in ("液厂", "接收站")]
    if priced:
        highs = sorted(priced, key=lambda x: x.price or 0, reverse=True)[:3]
        lows = sorted(priced, key=lambda x: x.price or 0)[:3]
        lines.append("## 💡 今日速览")
        if highs:
            h = "、".join(f"{x.company} {x.price:.0f}" for x in highs)
            lines.append(f"- 最高：{h}")
        if lows:
            l = "、".join(f"{x.company} {x.price:.0f}" for x in lows)
            lines.append(f"- 最低：{l}")
        lines.append("")

    lines.append("---")
    lines.append("数据来源：金联创、隆众资讯、重庆石油天然气交易中心。仅供参考，以官网报价为准。")
    return "\n".join(lines)


def build_title(records: list[PriceRecord], date_str: str = "") -> str:
    date_str = date_str or datetime.now().strftime("%m-%d")
    n = sum(1 for r in records if r.price is not None)
    return f"LNG东北三省价格 {date_str}（{n}条）"
