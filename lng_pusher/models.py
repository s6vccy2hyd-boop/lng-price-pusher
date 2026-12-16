"""数据模型与配置加载。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

import yaml


@dataclass
class PriceRecord:
    """一条价格记录。"""

    source: str                 # 数据源名称：chinacqpgx / jlc_index / jlc_quotes / longzhong
    source_label: str           # 中文来源名，用于展示
    province: str               # 辽宁 / 吉林 / 黑龙江（或"东北"表示区域）
    company: str                # 液厂 / 接收站名称
    kind: str                   # 液厂 / 接收站 / 指数
    date: str                   # YYYY-MM-DD
    price: Optional[float]      # 元/吨，可能缺失
    prev_price: Optional[float] = None
    change: Optional[float] = None      # 涨跌值
    change_pct: Optional[float] = None  # 涨跌幅 %
    note: str = ""              # 停机 / 暂不报价 / 持平等
    unit: str = "元/吨"
    raw: str = ""

    @property
    def display_price(self) -> str:
        if self.price is None:
            return self.note or "-"
        return f"{self.price:.0f}"

    @property
    def display_change(self) -> str:
        if self.change is None:
            return ""
        sign = "+" if self.change > 0 else ""
        return f"{sign}{self.change:.0f}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FetchResult:
    source: str
    source_label: str
    ok: bool
    records: list[PriceRecord] = field(default_factory=list)
    message: str = ""


def _env(name: str, fallback: str = "") -> str:
    v = os.environ.get(name, "").strip()
    return v if v else fallback


def load_config(path: str = "config.yaml") -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        cfg: dict[str, Any] = yaml.safe_load(f) or {}

    # 环境变量覆盖敏感配置（GitHub Secrets 注入）
    auth = cfg.setdefault("auth", {})
    auth["jlc_cookie"] = _env("JLC_COOKIE", auth.get("jlc_cookie", ""))
    auth["ms_cookie"] = _env("MS_COOKIE", auth.get("ms_cookie", ""))
    auth["jlc_user"] = _env("JLC_USER", auth.get("jlc_user", ""))
    auth["jlc_pass"] = _env("JLC_PASS", auth.get("jlc_pass", ""))
    auth["ms_user"] = _env("MS_USER", auth.get("ms_user", ""))
    auth["ms_pass"] = _env("MS_PASS", auth.get("ms_pass", ""))

    push = cfg.setdefault("push", {})
    push["pushplus_token"] = _env("PUSHPLUS_TOKEN", push.get("pushplus_token", ""))
    push["serverchan_sendkey"] = _env("SERVERCHAN_SENDKEY", push.get("serverchan_sendkey", ""))
    push["wecom_webhook"] = _env("WECOM_WEBHOOK", push.get("wecom_webhook", ""))

    cfg["longzhong_article_url"] = _env("LONGZHONG_ARTICLE_URL", cfg.get("longzhong_article_url", ""))
    cfg.setdefault("provinces", ["辽宁", "吉林", "黑龙江"])
    cfg.setdefault("web", {}).setdefault("output_dir", "site")
    return cfg
