"""后端配置：统一从 backend/.env 读取，测试可通过环境变量覆盖。"""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")


class Settings:
    """运行时配置。"""

    database_path: str = os.getenv("DATABASE_PATH", "data/companion.db")
    secret_key: str = os.getenv("SECRET_KEY", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv(
        "LLM_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3"
    )
    llm_model: str = os.getenv("LLM_MODEL", "doubao-seed-2-2-turbo-261215")
    llm_thinking: str = os.getenv("LLM_THINKING", "")


settings = Settings()
