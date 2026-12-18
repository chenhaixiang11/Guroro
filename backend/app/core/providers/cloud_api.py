"""OpenAI 兼容的云端 Provider，默认接入火山方舟豆包（Doubao）。"""

import httpx

from app.core.config import settings
from app.core.providers.base import ProviderError


class CloudAPIProvider:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.api_key = api_key or settings.llm_api_key
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.model = model or settings.llm_model
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, messages: list[dict]) -> str:
        if not self.api_key:
            raise ProviderError("LLM_API_KEY 未配置")

        payload: dict = {"model": self.model, "messages": messages, "stream": False}
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        if settings.llm_thinking:
            # 豆包 Seed 系列支持深度思考开关；聊天场景默认关闭以降低延迟
            payload["thinking"] = {"type": settings.llm_thinking}

        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"云端模型接口返回 {exc.response.status_code}：{exc.response.text[:200]}"
            ) from exc
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise ProviderError(f"云端模型接口调用失败：{exc}") from exc

        return content.strip()
