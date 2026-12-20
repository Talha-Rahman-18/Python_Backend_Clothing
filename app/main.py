import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db import connect_to_mongodb, close_mongodb_connection
from app.routes.product_routes import router as product_router
from app.routes.user_route import router as user_router
from app.routes.auth_route import router as auth_router
from app.routes.cart_route import router as cart_router
from app.routes.order_route import router as order_router
from app.agent.route import router as agent_router
from app.agent.conversation_rotuer import router as conversation_router

from app.models.user_model import create_indexes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongodb()

    await create_indexes()

    try:
        yield
    finally:
        await close_mongodb_connection()


app = FastAPI(
    title="OutfitCom API",
    description="Backend API for the OutfitCom clothing e-commerce platform",
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
):
    logger.error(
        "Unhandled exception on %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/")
async def home():
    return {"message": "OutfitCom API is running"}


app.include_router(product_router, prefix=settings.API_PREFIX)
app.include_router(user_router, prefix=settings.API_PREFIX)
app.include_router(auth_router,prefix=settings.API_PREFIX)
app.include_router(cart_router,prefix=settings.API_PREFIX)
app.include_router(order_router,prefix=settings.API_PREFIX)
app.include_router(agent_router,prefix="/api/v1/agent",tags=["AI Agent"])
app.include_router(conversation_router,prefix=settings.API_PREFIX)
