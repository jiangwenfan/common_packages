"""执行 pytest -m manual tests/test_notification 会向指定群实际发送一条消息。"""

from pathlib import Path

import pytest
from dotenv import dotenv_values

from jwf_common_python.notification.feishu import send_message


@pytest.mark.manual
def test_feishu_webhook_from_env() -> None:
    """仅读取本项目 .env 中的机器人配置，避免误用其他群的环境变量。"""
    config = dotenv_values(Path(__file__).resolve().parents[2] / ".env")
    url = config.get("FEISHU_WEBHOOK_URL")
    if not url:
        pytest.skip("请在项目根目录 .env 中填写 FEISHU_WEBHOOK_URL")

    result = send_message(
        url,
        "这是一条来自 jwf-common-python 的飞书机器人测试消息。",
        keyword=config.get("FEISHU_KEYWORD"),
        sign_secret=config.get("FEISHU_SIGN_SECRET"),
    )
    assert result.get("code") == 0, result
