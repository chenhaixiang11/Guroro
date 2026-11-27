"""FastAPI 入口：启动时初始化 SQLite 并写入角色种子数据。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.models.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="有记忆的虚拟伙伴", lifespan=lifespan)
app.include_router(router)
