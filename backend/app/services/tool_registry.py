"""四类工具注册表与路由：接口只按注册表与角色挂载判断，不写死 if/else。"""

import re

from app.services.tools import chinese_tutor, companion, llm_tutor, math_tutor

TOOL_REGISTRY: dict[str, dict] = {
    "math_tutor": {
        "code": "math_tutor",
        "name": "教数学",
        "description": "一元二次方程与基础四则运算",
        "handler": math_tutor.run,
    },
    "chinese_tutor": {
        "code": "chinese_tutor",
        "name": "教语文",
        "description": "修辞、古诗、文言与病句",
        "handler": chinese_tutor.run,
    },
    "llm_tutor": {
        "code": "llm_tutor",
        "name": "教 AI 大模型",
        "description": "RAG、Transformer、微调等概念讲解",
        "handler": llm_tutor.run,
    },
    "companion": {
        "code": "companion",
        "name": "情感陪伴",
        "description": "情绪倾听与陪伴聊天",
        "handler": companion.run,
    },
}

# 路由关键词（按正则匹配）：按 math → chinese → llm 的顺序匹配
# 数学的「解」需带上下文（如「解 x」「解方程」），避免「解释比喻」被误判成数学
TOOL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "math_tutor": (
        r"解方程",
        r"求解",
        r"方程",
        r"计算",
        r"x²",
        r"x\^2",
        r"因式分解",
        r"求根",
        r"解\s*[xX0-9(]",
    ),
    "chinese_tutor": ("比喻", "修辞", "古诗", "文言", "病句", "近义词"),
    "llm_tutor": ("rag", "大模型", "transformer", "微调", "prompt", "embedding"),
}

ROUTE_ORDER = ("math_tutor", "chinese_tutor", "llm_tutor")


def public_tools() -> list[dict]:
    """对外暴露的工具信息（不含处理函数）。"""
    return [
        {"code": item["code"], "name": item["name"], "description": item["description"]}
        for item in TOOL_REGISTRY.values()
    ]


def route_tool(message: str, mounted_tools: list[str], active_tool: str) -> str:
    """纯函数：命中关键词且已挂载则采用；否则回退当前工具；当前工具非法时回退 companion。"""
    if active_tool not in TOOL_REGISTRY:
        raise ValueError(f"工具 {active_tool} 未注册")

    lowered = message.lower()
    for code in ROUTE_ORDER:
        if code not in mounted_tools:
            continue
        keywords = TOOL_KEYWORDS[code]
        if any(re.search(keyword, lowered) for keyword in keywords):
            return code

    if active_tool in mounted_tools:
        return active_tool
    return "companion"
