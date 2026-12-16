"""微信推送通道：PushPlus / Server酱 / 企业微信群机器人。"""
from __future__ import annotations

import json
import logging

import requests

logger = logging.getLogger(__name__)

UA = "lng-price-pusher/1.0"


def _post_json(url: str, payload: dict, timeout: int = 15) -> tuple[bool, str]:
    try:
        resp = requests.post(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": UA},
            timeout=timeout,
        )
        body = resp.text
        ok = resp.status_code == 200
        return ok, body[:300]
    except requests.RequestException as e:
        logger.error("推送异常 %s: %s", url, e)
        return False, str(e)


def push_pushplus(token: str, title: str, content_md: str) -> tuple[bool, str]:
    """推送加：一对一推送到微信公众号模板消息。"""
    if not token:
        return False, "未配置 PUSHPLUS_TOKEN"
    ok, body = _post_json(
        "https://www.pushplus.plus/send",
        {"token": token, "title": title, "content": content_md, "template": "markdown"},
    )
    return ok, f"PushPlus: {body}"


def push_serverchan(sendkey: str, title: str, content_md: str) -> tuple[bool, str]:
    """Server酱 Turbo。"""
    if not sendkey:
        return False, "未配置 SERVERCHAN_SENDKEY"
    url = f"https://sctapi.ftqq.com/{sendkey}.send"
    try:
        resp = requests.post(
            url,
            data={"title": title, "desp": content_md},
            headers={"User-Agent": UA},
            timeout=15,
        )
        return resp.status_code == 200, f"Server酱: {resp.text[:200]}"
    except requests.RequestException as e:
        return False, f"Server酱异常: {e}"


def push_wecom(webhook: str, content_md: str) -> tuple[bool, str]:
    """企业微信群机器人（markdown 类型，最长约 4096 字节）。"""
    if not webhook:
        return False, "未配置 WECOM_WEBHOOK"
    # 企业微信 markdown 上限 4096 字节
    text = content_md
    if len(text.encode("utf-8")) > 3800:
        text = text.encode("utf-8")[:3800].decode("utf-8", "ignore") + "\n…(已截断，完整见网页)"
    ok, body = _post_json(webhook, {"msgtype": "markdown", "markdown": {"content": text}})
    return ok, f"企业微信: {body}"


def push_all(push_cfg: dict, title: str, content_md: str) -> list[tuple[str, bool, str]]:
    """按配置推送所有已配置通道，返回逐通道结果。"""
    results = []
    token = push_cfg.get("pushplus_token") or ""
    if token:
        ok, msg = push_pushplus(token, title, content_md)
        results.append(("PushPlus", ok, msg))
    sckey = push_cfg.get("serverchan_sendkey") or ""
    if sckey:
        ok, msg = push_serverchan(sckey, title, content_md)
        results.append(("Server酱", ok, msg))
    wecom = push_cfg.get("wecom_webhook") or ""
    if wecom:
        ok, msg = push_wecom(wecom, content_md)
        results.append(("企业微信", ok, msg))
    if not results:
        results.append(("无", False, "未配置任何推送通道（PUSHPLUS_TOKEN / SERVERCHAN_SENDKEY / WECOM_WEBHOOK）"))
    return results
