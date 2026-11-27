"""规则兜底 Provider：云端不可用时按关键词规则生成角色回复。

角色口吻全部来自人设卡（catchphrase / name），本模块不写死任何角色台词。
"""

from typing import Any

from app.core.providers.base import ProviderError
from app.services.character_service import fallback_replies

# 关键词 → 意图，按顺序匹配，命中即返回
_INTENT_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("farewell", ("再见", "拜拜", "晚安", "先这样")),
    (
        "negative",
        ("累", "难过", "压力", "焦虑", "烦", "委屈", "崩溃", "不开心", "想哭"),
    ),
    ("positive", ("开心", "高兴", "太好了", "好棒", "哈哈")),
    ("greeting", ("你好", "嗨", "在吗", "早上好", "晚上好", "hello", "hi")),
    ("question", ("？", "?", "吗", "呢", "怎么", "为什么", "什么")),
]

# 通用句式，不含任何角色专属台词
_REPLY_RULES: dict[str, str] = {
    "farewell": "好，那先这样，我随时都在。",
    "negative": "「{text}」——我听到了，你不用一个人扛着。愿意多说一点吗？",
    "positive": "看你这么开心，我也跟着高兴，快跟我讲讲。",
    "greeting": "我在呢，今天想聊点什么？",
    "question": "这个问题我们慢慢捋，你能再说具体一点吗？",
    "default": "嗯，我在听，你继续说。",
}


def _clip(text: str, limit: int = 24) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def _detect_intent(text: str) -> str:
    lowered = text.lower()
    for intent, keywords in _INTENT_RULES:
        if any(keyword in lowered for keyword in keywords):
            return intent
    return "default"


class LocalRuleProvider:
    """离线兜底：按意图匹配固定句式，并在开头带上角色口头禅。"""

    def __init__(self, character: dict[str, Any] | None = None) -> None:
        self.character = character or {}
        self.catchphrase = str(self.character.get("catchphrase", "")).strip()
        # 角色专属句式来自人设卡；缺失时退回通用句式
        self.replies = dict(self.character.get("fallback_replies") or {})
        code = str(self.character.get("code", "")).strip()
        if not self.replies and code:
            self.replies = fallback_replies(code)

    def generate(self, messages: list[dict]) -> str:
        last_user = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                last_user = str(message.get("content", "")).strip()
                break
        if not last_user:
            raise ProviderError("没有可回复的用户消息")

        intent = _detect_intent(last_user)
        template = self.replies.get(intent) or _REPLY_RULES[intent]
        body = template.format(text=_clip(last_user))
        return f"{self.catchphrase}{body}" if self.catchphrase else body
