"""数据源抓取器。"""
from .chinacqpgx import fetch_chinacqpgx
from .jlc import fetch_jlc_index, fetch_jlc_quotes
from .longzhong import fetch_longzhong

__all__ = [
    "fetch_chinacqpgx",
    "fetch_jlc_index",
    "fetch_jlc_quotes",
    "fetch_longzhong",
]
