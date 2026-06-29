from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.grpc.client import user_service_client
from app.grpc.server import start_grpc_server
from app.routers.auth import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    grpc_server = await start_grpc_server()
    yield
    await grpc_server.stop(grace=5)
    await user_service_client.close()


app = FastAPI(title="Auth Service", version="1.0.0", lifespan=lifespan)

app.include_router(auth_router)
