from contextlib import asynccontextmanager
import sys

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agents.insurance_advisor import init_insurance_agent
from app.core.config import settings
from app.core.exceptions import ApplicationError
from app.core.logging import configure_logging, get_logger
from app.infra.checkpointer import close_checkpointer, init_checkpointer
from app.infra.database import check_database, close_database
from app.modules.chat.router import router as chat_router
from app.modules.chat_thread.exceptions import ChatThreadNotFoundError
from app.modules.chat_thread.router import router as chat_thread_router
from app.modules.insurance_plan.router import router as insurance_plan_router
from app.modules.product.router import router as product_router
from app.rag import close_rag

configure_logging(settings.logging.level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("应用启动中", app=settings.app.name)

    try:
        await check_database()
        checkpointer = await init_checkpointer()
        app.state.agent = init_insurance_agent(checkpointer)
        yield
    finally:
        logger.info("应用关闭中")
        close_rag()
        await close_checkpointer()
        await close_database()


app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(product_router)
app.include_router(insurance_plan_router)
app.include_router(chat_router)
app.include_router(chat_thread_router)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "service": settings.app.name}


@app.exception_handler(ChatThreadNotFoundError)
def handle_exception(request: Request, exc: Exception):
    logger.error("会话不存在", path=str(request.url), detail=str(exc))
    return JSONResponse(
        status_code=400,
        content={
            "code": "CHAT_THREAD_NOT_FOUND",
            "message": "会话不存在或者不属于当前用户",
        },
    )


@app.exception_handler(ApplicationError)
async def handle_application_error(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
        },
    )


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )
