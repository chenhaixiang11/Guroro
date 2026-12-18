"""FastAPI 入口：启动时初始化 SQLite 并写入角色种子数据。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.routes import router
from app.core.config import settings
from app.models.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.secret_key:
        raise RuntimeError("SECRET_KEY 未配置：请在 backend/.env 中设置 SECRET_KEY")
    init_db()
    yield


app = FastAPI(title="有记忆的虚拟伙伴", lifespan=lifespan)
app.include_router(router)
app.include_router(auth_router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """把 FastAPI 默认的错误列表压平成一条可读字符串，与 api.md 约定一致。"""
    messages = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"] if part != "body")
        messages.append(f"{field}: {error['msg']}" if field else error["msg"])
    return JSONResponse(status_code=422, content={"detail": "；".join(messages)})
