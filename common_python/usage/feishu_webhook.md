# 飞书群机器人 Webhook

使用 `send_message` 向飞书自定义群机器人发送纯文本或富文本消息。自定义关键词和签名校验可以单独启用，也可以同时启用。

## 安装与配置

使用 Python 3.11 或更高的 3.x 版本。

```bash
python -m pip install jwf-common-python==1.0.5
```

按[飞书自定义机器人指南](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot?lang=zh-CN)创建机器人，并根据群里的安全设置配置环境变量。

| 环境变量 | Python 参数 | 填写内容 |
| --- | --- | --- |
| `FEISHU_WEBHOOK_URL` | `webhook_url` | 必填，机器人的 Webhook 地址 |
| `FEISHU_KEYWORD` | `keyword` | 需要自动补词时，填写机器人配置的一个关键词 |
| `FEISHU_SIGN_SECRET` | `sign_secret` | 开启签名校验时，填写机器人提供的密钥 |

## Python 调用

公共包只使用调用方传入的参数。下面的示例由调用方读取环境变量。

### 纯文本

如果机器人未启用签名校验，且正文已满足关键词要求，只需传入地址和正文。

```python
import os

from jwf_common_python.notification.feishu import send_message

result = send_message(os.environ["FEISHU_WEBHOOK_URL"], "任务通知已发送")
print(result)
```

### 富文本、关键词与签名

传入 `sign_secret` 后，公共包会自动生成时间戳和签名。富文本标题 `title` 可以省略。

```python
import os

from jwf_common_python.notification.feishu import send_message

result = send_message(
    os.environ["FEISHU_WEBHOOK_URL"],
    content="服务已重启",
    msg_type="post",
    title="部署结果",
    keyword=os.getenv("FEISHU_KEYWORD"),
    sign_secret=os.getenv("FEISHU_SIGN_SECRET"),
)
if result.get("code") != 0:
    print("发送失败", result.get("code"), result.get("msg"))
```

请求默认超时为 10 秒，可通过 `timeout` 调整。返回值保留飞书响应中的全部 JSON 字段，`code` 为 `0` 表示发送成功。

## 关键词何时自动补上

传入非空的 `keyword` 后，纯文本只检查正文，富文本同时检查标题和正文。只要任一处包含该关键词，就保留原文。都没有时，在正文末尾另起一行追加 `<< 关键词 >>`。正文已有换行结尾时，不再额外换行。

例如，设置 `FEISHU_KEYWORD=通知` 后，上面的富文本示例保留标题“部署结果”，正文显示为

```text
服务已重启
<< 通知 >>
```

| 消息类型 | 传入的关键词 | 标题 | 原始正文 | 实际发送的正文 |
| --- | --- | --- | --- | --- |
| 纯文本 | 通知 | — | 服务已重启 | 服务已重启<br>`<< 通知 >>` |
| 纯文本 | 通知 | — | 任务通知已发送 | 任务通知已发送 |
| 富文本 | 通知 | 部署通知 | 服务已重启 | 服务已重启 |
| 富文本 | 通知 | 部署结果 | 服务已重启 | 服务已重启<br>`<< 通知 >>` |
| 纯文本 | 未传入 | — | 服务已重启 | 服务已重启 |

匹配区分大小写，只检查传入的那个关键词。省略 `keyword` 或传入空字符串时，公共包不会补词。若机器人启用了关键词校验，消息仍需包含飞书端配置的至少一个关键词。

## 命令行调用

在调用方的 `wenfan_tools_cli/feishu_tools/` 目录执行。脚本会读取上表中的环境变量，以下两条发送命令各向群里发送一条消息。

```bash
python -m pip install -r requirements.txt
python feishu_webhook.py text "服务已重启"
python feishu_webhook.py post --title "部署结果" --content "服务已重启"
```

## 本地测试

在公共包根目录运行 `pytest tests/test_notification`，默认使用模拟请求。

如需真实发送一条测试消息，参照 [`.env.example`](../.env.example) 在公共包根目录的 `.env` 中填写机器人配置，再运行 `pytest -m manual tests/test_notification`。
