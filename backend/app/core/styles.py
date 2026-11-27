"""四种情感风格配置：风格只改措辞与长度，不改事实。"""

STYLE_CONFIG: dict[str, dict] = {
    "cold": {
        "code": "cold",
        "name": "高冷",
        "address": "你",
        "punctuation": "",
        "follow_up": False,
        "max_chars": 60,
    },
    "gentle": {
        "code": "gentle",
        "name": "温柔",
        "address": "你",
        "punctuation": "~",
        "follow_up": True,
        "max_chars": 200,
    },
    "humorous": {
        "code": "humorous",
        "name": "幽默",
        "address": "你",
        "punctuation": "～",
        "follow_up": False,
        "max_chars": 160,
    },
    "lively": {
        "code": "lively",
        "name": "活泼",
        "address": "你呀",
        "punctuation": "！",
        "follow_up": True,
        "max_chars": 180,
    },
}
