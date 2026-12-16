"""统一 HTTP 客户端：超时、UA、重试、Cookie。"""
from __future__ import annotations

import logging
import time
from typing import Optional

import requests

logger = logging.getLogger(__name__)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


class HttpClient:
    def __init__(self, cookie: str = "", timeout: int = 20):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }
        )
        if cookie:
            self.set_cookie(cookie)
        self.timeout = timeout

    def set_cookie(self, cookie: str) -> None:
        """接受浏览器复制的整串 Cookie（k=v; k2=v2）。"""
        cookie = cookie.strip()
        if not cookie:
            return
        for part in cookie.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                self.session.cookies.set(k.strip(), v.strip())

    def get(self, url: str, retries: int = 3, **kwargs) -> Optional[requests.Response]:
        return self._request("GET", url, retries, **kwargs)

    def post(self, url: str, retries: int = 2, **kwargs) -> Optional[requests.Response]:
        return self._request("POST", url, retries, **kwargs)

    def _request(self, method: str, url: str, retries: int, **kwargs):
        kwargs.setdefault("timeout", self.timeout)
        last_err = None
        for i in range(retries):
            try:
                resp = self.session.request(method, url, **kwargs)
                if resp.status_code in (429, 503) and i < retries - 1:
                    time.sleep(1.5 * (i + 1))
                    continue
                return resp
            except requests.RequestException as e:
                last_err = e
                logger.warning("请求失败 %s %s (%s/%s): %s", method, url, i + 1, retries, e)
                time.sleep(1.0 * (i + 1))
        logger.error("请求最终失败 %s %s: %s", method, url, last_err)
        return None


def looks_blocked(html: str) -> bool:
    """判断是否被风控/登录墙拦截。"""
    if not html:
        return True
    head = html[:3000]
    blocked_keywords = ["安全验证", "滑块验证", "请登录", "请先登录", "访问验证", "验证码"]
    return any(k in head for k in blocked_keywords)
