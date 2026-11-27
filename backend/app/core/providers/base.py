"""聊天 Provider 统一接口：业务层只依赖本接口，不直接拼回复。"""

from typing import Protocol


class ProviderError(RuntimeError):
    """Provider 调用失败，调用方可据此回退到其他 Provider。"""


class ChatProvider(Protocol):
    """OpenAI 格式消息进、助手回复文本出。"""

    def generate(self, messages: list[dict]) -> str:
        """messages 形如 [{"role": "system"|"user"|"assistant", "content": "..."}]。"""
        ...
