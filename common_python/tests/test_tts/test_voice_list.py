"""验证音色列表、扩展字段及数据隔离；不访问外部服务。"""

from copy import deepcopy
from typing import Any
from unittest.mock import patch

import pytest

from jwf_common_python.tts import TTSTencent, TTSVoiceList


COMMON_VOICE: dict[str, Any] = {
    "name": "智斌",
    "voice_id": 501000,
    "description": "磁性男声",
    "gender": "男",
    "supplier": "腾讯云",
    "category": "阅读",
    "voice_key": "tencent_501000",
}


def test_voice_list_returns_local_tencent_voices_without_sdk() -> None:
    with patch("jwf_common_python.tts.tencent.tencent._create_client") as create:
        original = TTSTencent.get_voices()
        voices = TTSVoiceList.get_voices()
        create.assert_not_called()
    assert len(voices) == len(original) == 5
    assert voices[0] == {
        **COMMON_VOICE,
        "other": {
            "languages": ["中文", "英文"],
            "sample_rates": [8000, 16000, 24000],
            "emotions": ["中性"],
            "enable_latex": False,
            "model": "大模型",
        },
    }
    for voice, source in zip(voices, original):
        assert set(voice) == {*COMMON_VOICE, "other"}
        assert {**{key: voice[key] for key in COMMON_VOICE}, **voice["other"]} == source


def test_voice_list_keeps_unique_keys_for_existing_voices() -> None:
    voices = TTSVoiceList.get_voices()
    keys = [voice["voice_key"] for voice in voices]
    assert all(isinstance(key, str) and key.strip() for key in keys)
    assert len(keys) == len(set(keys))
    assert all(type(voice["voice_id"]) is int for voice in voices)

    # 固定现有供应商音色与稳定键的对应关系，同时检查列表顺序。
    assert [(voice["supplier"], voice["voice_id"], voice["voice_key"]) for voice in voices] == [
        ("腾讯云", 501000, "tencent_501000"),
        ("腾讯云", 501003, "tencent_501003"),
        ("腾讯云", 501002, "tencent_501002"),
        ("腾讯云", 601013, "tencent_601013"),
        ("腾讯云", 403011, "tencent_403011"),
    ]


def test_voice_list_keeps_voice_key_when_display_name_changes() -> None:
    sources = TTSTencent.get_voices()
    original = TTSVoiceList.get_voices()[0]
    sources[0]["name"] = "新的展示名"

    with patch.object(TTSTencent, "get_voices", return_value=sources):
        assert TTSVoiceList.get_voices()[0] == {**original, "name": "新的展示名"}


@pytest.mark.parametrize("extras", [{}, {"new_feature": ["value"], "enabled": False}])
def test_voice_list_groups_arbitrary_extras_and_preserves_order(
    extras: dict[str, Any],
) -> None:
    custom_voice = dict(COMMON_VOICE, voice_id="custom", voice_key="tencent_custom")
    sources = [dict(COMMON_VOICE, **extras), custom_voice]
    original = deepcopy(sources)
    with patch.object(TTSTencent, "get_voices", return_value=sources) as get_voices:
        voices = TTSVoiceList.get_voices()
        get_voices.assert_called_once_with()
    assert voices == [
        {**COMMON_VOICE, "other": extras},
        {**custom_voice, "other": {}},
    ]
    assert sources == original


def test_voice_list_returns_independent_nested_data() -> None:
    sources = [{**COMMON_VOICE, "languages": ["中文"], "metadata": {"tags": []}}]
    original = deepcopy(sources)
    with patch.object(TTSTencent, "get_voices", return_value=sources):
        voices = TTSVoiceList.get_voices()
        voices[0]["name"] = "changed"
        voices[0]["other"]["languages"].append("英文")
        voices[0]["other"]["metadata"]["tags"].append("changed")
        voices.clear()
        assert TTSVoiceList.get_voices() == [
            {**COMMON_VOICE, "other": {"languages": ["中文"], "metadata": {"tags": []}}}
        ]
    assert sources == original


def test_voice_list_handles_empty_supplier_list() -> None:
    with patch.object(TTSTencent, "get_voices", return_value=[]):
        assert TTSVoiceList.get_voices() == []
