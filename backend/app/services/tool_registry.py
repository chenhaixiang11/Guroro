"""四类工具注册表：路由只按注册表与角色挂载判断，不写死 if/else。"""

TOOL_REGISTRY: dict[str, dict] = {
    "math_tutor": {
        "code": "math_tutor",
        "name": "教数学",
        "description": "一元二次方程与基础四则运算",
    },
    "chinese_tutor": {
        "code": "chinese_tutor",
        "name": "教语文",
        "description": "修辞、古诗、文言与病句",
    },
    "llm_tutor": {
        "code": "llm_tutor",
        "name": "教 AI 大模型",
        "description": "RAG、Transformer、微调等概念讲解",
    },
    "companion": {
        "code": "companion",
        "name": "情感陪伴",
        "description": "情绪倾听与陪伴聊天",
    },
}
