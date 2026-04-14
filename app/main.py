from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.core.logging import setup_logging
from app.db.session import init_db
from app.middleware import RequestLogMiddleware

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="LoL Draft Bot V4.2", version="0.4.2", lifespan=lifespan)
app.add_middleware(RequestLogMiddleware)
app.include_router(router)
