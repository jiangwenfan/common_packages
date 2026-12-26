"""使用模拟 HTTP 请求验证飞书群机器人，不访问真实 Webhook。"""

import json
from collections.abc import Iterator
from unittest.mock import Mock, patch

import pytest
import requests

from jwf_common_python.notification.feishu import send_message

URL = "https://example.invalid/bot/v2/hook/test"


@pytest.fixture
def post() -> Iterator[Mock]:
    with patch("requests.post") as mock:
        mock.return_value.json.return_value = {"code": 0, "msg": "success"}
        yield mock


def test_text_without_security_settings(post: Mock) -> None:
    result = send_message(URL, "任务完成")
    assert result == {"code": 0, "msg": "success"}
    post.assert_called_once()
    assert post.call_args.args == (URL,)
    options = post.call_args.kwargs
    assert options["timeout"] == 10
    assert options["allow_redirects"] is False
    assert options["headers"]["Content-Type"] == "application/json; charset=utf-8"
    assert "任务完成".encode() in options["data"]
    assert json.loads(options["data"]) == {
        "msg_type": "text",
        "content": {"text": "任务完成"},
    }


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("完成", "完成\n<< 通知 >>"),
        ("第一行\n第二行", "第一行\n第二行\n<< 通知 >>"),
        ("完成\n", "完成\n<< 通知 >>"),
        ("完成\r\n", "完成\r\n<< 通知 >>"),
        ("", "<< 通知 >>"),
        ("任务通知已发送", "任务通知已发送"),
        ("完成\n<< 通知 >>", "完成\n<< 通知 >>"),
    ],
)
def test_text_keyword_ignores_unused_title(
    post: Mock, content: str, expected: str
) -> None:
    send_message(URL, content, keyword="通知", title="通知", timeout=3)
    assert post.call_args.kwargs["timeout"] == 3
    assert json.loads(post.call_args.kwargs["data"]) == {
        "msg_type": "text",
        "content": {"text": expected},
    }


@pytest.mark.parametrize(
    ("title", "content", "expected"),
    [
        ("状态", "完成", "完成\n<< 通知 >>"),
        ("状态", "完成\n", "完成\n<< 通知 >>"),
        ("任务通知", "完成", "完成"),
        ("", "收到通知", "收到通知"),
    ],
)
def test_post_with_keyword_and_signature(
    post: Mock, title: str, content: str, expected: str
) -> None:
    with patch("time.time", return_value=1599360473.9):
        send_message(
            URL, content, msg_type="post", title=title, keyword="通知", sign_secret="测试签名"
        )

    # 使用 OpenSSL 独立计算的固定值，避免在测试中复制签名实现。
    payload = json.loads(post.call_args.kwargs["data"])
    assert payload == {
        "msg_type": "post",
        "timestamp": "1599360473",
        "sign": "IQx1bnfwW3lRJjTm9YpwIqhEYdPVG9JOnYKApKKZwDA=",
        "content": {
            "post": {
                "zh_cn": {
                    "title": title,
                    "content": [[{"tag": "text", "text": expected}]],
                }
            }
        },
    }


def test_signature_without_keyword(post: Mock) -> None:
    with patch("time.time", side_effect=[1599360473, 1599360474]):
        send_message(URL, "完成", sign_secret="测试签名")
        send_message(URL, "完成", sign_secret="测试签名")
    first, second = [json.loads(call.kwargs["data"]) for call in post.call_args_list]
    assert first["content"] == second["content"] == {"text": "完成"}
    assert first["timestamp"] != second["timestamp"]
    assert first["sign"] != second["sign"]


@pytest.mark.parametrize(("status", "code"), [(200, 19024), (400, 19021)])
def test_preserve_feishu_errors(post: Mock, status: int, code: int) -> None:
    response = {"code": code, "msg": "校验失败", "data": {}, "extra": {"id": "abc"}}
    post.return_value.status_code = status
    post.return_value.json.return_value = response
    assert send_message(URL, "完成") == response


def test_timeout_does_not_expose_webhook(post: Mock) -> None:
    post.side_effect = requests.Timeout(f"Timeout: {URL}")
    result = send_message(URL, "完成")
    assert result["code"] == -1
    assert URL not in result["msg"]


@pytest.mark.parametrize(("status", "code"), [(502, 502), (200, -1)])
def test_invalid_response(post: Mock, status: int, code: int) -> None:
    post.return_value.status_code = status
    post.return_value.json.side_effect = requests.exceptions.JSONDecodeError("bad", "", 0)
    assert send_message(URL, "完成")["code"] == code


def test_reject_unknown_message_type_before_request(post: Mock) -> None:
    with pytest.raises(ValueError, match="msg_type"):
        send_message(URL, "完成", msg_type="image")  # type: ignore[arg-type]
    post.assert_not_called()
