#!/usr/bin/env python3
"""LNG 东北三省价格：抓取 → 生成报告 → 微信推送 → 更新网页。

用法：
  python run_daily.py                # 完整流程
  python run_daily.py --no-push      # 只抓取+生成本地报告
  python run_daily.py --only public  # 只跑公开数据源
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

from lng_pusher.fetchers import (
    fetch_chinacqpgx,
    fetch_jlc_index,
    fetch_jlc_quotes,
    fetch_longzhong,
)
from lng_pusher.html_report import build_html
from lng_pusher.http_client import HttpClient
from lng_pusher.models import load_config
from lng_pusher.pushers import push_all
from lng_pusher.report import build_markdown, build_title, merge_records

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("lng")


def main() -> int:
    parser = argparse.ArgumentParser(description="东北 LNG 价格日报")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--no-push", action="store_true", help="不推送微信")
    parser.add_argument("--only", choices=["public", "all"], default="all")
    args = parser.parse_args()

    cfg = load_config(args.config)
    provinces = cfg.get("provinces") or ["辽宁", "吉林", "黑龙江"]
    auth = cfg.get("auth") or {}
    src_cfg = cfg.get("sources") or {}
    web_cfg = cfg.get("web") or {}

    client = HttpClient(cookie=auth.get("ms_cookie", ""))
    results = []

    # ---- 抓取 ----
    if src_cfg.get("chinacqpgx", True):
        logger.info("抓取 重庆石油天然气交易中心 …")
        results.append(fetch_chinacqpgx(HttpClient(), provinces))

    if src_cfg.get("jlc_index", True):
        logger.info("抓取 金联创东北价格指数 …")
        results.append(fetch_jlc_index(HttpClient(), provinces))

    if args.only == "all" and src_cfg.get("jlc_quotes", True):
        logger.info("抓取 金联创挂牌价（需 Cookie）…")
        results.append(
            fetch_jlc_quotes(
                HttpClient(),
                provinces,
                cookie=auth.get("jlc_cookie", ""),
                user=auth.get("jlc_user", ""),
                password=auth.get("jlc_pass", ""),
            )
        )

    if args.only == "all" and src_cfg.get("longzhong", True):
        logger.info("抓取 隆众东北LNG工厂价格汇总表 …")
        results.append(
            fetch_longzhong(
                HttpClient(),
                provinces,
                cookie=auth.get("ms_cookie", ""),
                article_url=cfg.get("longzhong_article_url", ""),
            )
        )

    # ---- 聚合 ----
    records = merge_records(results, provinces)
    today = datetime.now().strftime("%Y-%m-%d")
    md = build_markdown(records, results, title=web_cfg.get("title", "东北 LNG 价格日报"), date_str=today)
    title = build_title(records)

    # ---- 本地输出 ----
    out_dir = Path(web_cfg.get("output_dir", "site"))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(
        build_html(records, results, title=web_cfg.get("title", "东北 LNG 价格日报"), date_str=today),
        encoding="utf-8",
    )
    Path("data").mkdir(exist_ok=True)
    Path("data/latest.md").write_text(md, encoding="utf-8")
    Path("data/latest.json").write_text(
        json.dumps([r.to_dict() for r in records], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    # 追加历史（供网页趋势/后续分析）
    hist = Path("data/history.jsonl")
    with hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"date": today, "records": [r.to_dict() for r in records]}, ensure_ascii=False) + "\n")

    print("\n" + md + "\n")

    # ---- 推送 ----
    if args.no_push:
        logger.info("--no-push：已跳过微信推送。")
    else:
        push_results = push_all(cfg.get("push") or {}, title, md)
        for name, ok, msg in push_results:
            logger.info("推送 [%s] %s %s", name, "成功" if ok else "失败", msg)

    logger.info("完成：记录 %d 条，网页 %s", len(records), out_dir / "index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
