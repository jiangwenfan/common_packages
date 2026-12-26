"""通过飞书自定义机器人 Webhook 发送纯文本或富文本消息。"""

import base64
import hmac
import json
import time
from typing import Any, Literal

import requests


def _build_payload(
    msg_type: Literal["text", "post"], content: str, title: str, keyword: str | None
) -> dict[str, Any]:
    """飞书只在实际发送的文本字段中匹配关键词。"""
    if msg_type not in ("text", "post"):
        raise ValueError("msg_type 仅支持 text 或 post")

    visible_title = title if msg_type == "post" else ""
    if keyword and keyword not in content and keyword not in visible_title:
        # 复用正文末尾已有的换行，避免关键词前多出空行。
        separator = "\n" if content and not content.endswith("\n") else ""
        content = f"{content}{separator}<< {keyword} >>"

    if msg_type == "text":
        return {"msg_type": "text", "content": {"text": content}}

    # 富文本正文由段落组成，每段包含一组行内元素。
    post = {"title": title, "content": [[{"tag": "text", "text": content}]]}
    return {"msg_type": "post", "content": {"post": {"zh_cn": post}}}


def _signature(secret: str) -> dict[str, str]:
    """飞书以秒级时间戳、换行和密钥作为 HMAC 的键，对空字节串签名。"""
    timestamp = str(int(time.time()))
    key = f"{timestamp}\n{secret}".encode("utf-8")
    digest = hmac.digest(key, b"", "sha256")
    return {"timestamp": timestamp, "sign": base64.b64encode(digest).decode("ascii")}


def send_message(
    webhook_url: str,
    content: str,
    *,
    msg_type: Literal["text", "post"] = "text",
    title: str = "",
    keyword: str | None = None,
    sign_secret: str | None = None,
    timeout: float = 10,
) -> dict[str, Any]:
    """返回飞书完整 JSON。缺失的关键词单独追加到正文末行，可同时启用签名。"""
    payload = _build_payload(msg_type, content, title, keyword)
    if sign_secret:
        payload.update(_signature(sign_secret))

    try:
        # 直接发送 UTF-8，避免中文转义后占用额外的消息字节数。
        response = requests.post(
            webhook_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=timeout,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        # 请求异常的原文可能包含完整 Webhook 地址。
        return {"code": -1, "msg": f"飞书请求失败（{type(exc).__name__}）"}
    return _parse_response(response)


def _parse_response(response: requests.Response) -> dict[str, Any]:
    """HTTP 错误也可能携带飞书业务错误码，优先保留完整响应。"""
    try:
        result = response.json()
    except requests.exceptions.JSONDecodeError:
        result = None

    if isinstance(result, dict):
        return result
    code = response.status_code if not 200 <= response.status_code < 300 else -1
    return {"code": code, "msg": "飞书未返回有效的 JSON 对象"}
