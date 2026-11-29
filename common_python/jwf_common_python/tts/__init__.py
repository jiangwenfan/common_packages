"""文本转语音服务，腾讯云 SDK 在创建客户端时按需加载。"""

from .tencent import TTSTencent, TextToVoiceOptions
from .voice_list import TTSVoiceList

__all__ = ["TTSTencent", "TextToVoiceOptions", "TTSVoiceList"]
